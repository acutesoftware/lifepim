import base64
import json
import os
import sqlite3
import sys
import tempfile
import unittest

from flask import Flask


root_folder = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src"))
if root_folder not in sys.path:
    sys.path.append(root_folder)

from common import areas, data
from modules.apps import schema as apps_model
from modules.apps.routes import apps_bp


PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)


class TestAppsWorkbench(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tempdir.name, "lifepim.db")
        self.runs_dir = os.path.join(self.tempdir.name, "app runs ü")
        self.old_conn, self.old_db = data.conn, data.DB_FILE
        self.old_runs = os.environ.get("LIFEPIM_APP_RUNS_DIR")
        os.environ["LIFEPIM_APP_RUNS_DIR"] = self.runs_dir
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        data.conn, data.DB_FILE = self.conn, self.db_path
        areas.ensure_areas_schema(self.conn)
        apps_model.ensure_apps_schema(self.conn)

    def tearDown(self):
        data.conn, data.DB_FILE = self.old_conn, self.old_db
        if self.old_runs is None:
            os.environ.pop("LIFEPIM_APP_RUNS_DIR", None)
        else:
            os.environ["LIFEPIM_APP_RUNS_DIR"] = self.old_runs
        self.conn.close()
        self.tempdir.cleanup()

    def _script(self, name, body):
        path = os.path.join(self.tempdir.name, name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(body)
        return path

    def _create_generator(self, output_config=None):
        script = self._script(
            "generator ü.py",
            "import argparse, base64, json, pathlib, sys\n"
            "p=argparse.ArgumentParser(); p.add_argument('--width'); p.add_argument('--enabled'); "
            "p.add_argument('--note'); p.add_argument('--output'); p.add_argument('--argv')\n"
            "a=p.parse_args(); pathlib.Path(a.output).parent.mkdir(parents=True, exist_ok=True)\n"
            f"pathlib.Path(a.output).write_bytes(base64.b64decode({base64.b64encode(PNG)!r}))\n"
            "pathlib.Path(a.argv).write_text(json.dumps(sys.argv[1:], ensure_ascii=False), encoding='utf-8')\n",
        )
        schema = {"version": 1, "parameters": [
            {"name": "width", "label": "Width", "type": "integer", "default": "10", "required": True},
            {"name": "enabled", "label": "Enabled", "type": "boolean", "default": "1"},
            {"name": "note", "label": "Note", "type": "text", "default": "default"},
        ]}
        outputs = output_config or {"version": 1, "outputs": [
            {"key": "image", "label": "Image", "path": "{output_dir}/image ü.png", "required": True, "preview": "image"},
            {"key": "argv", "label": "Arguments", "path": "{output_dir}/argv.txt", "required": True, "preview": "text"},
        ]}
        app_id = apps_model.create_app({
            "title": "Fixture Generator",
            "kind": "Script",
            "actions": [{
                "action_name": "Generate", "action_type": "EXECUTABLE", "command": sys.executable,
                "arguments": f'"{script}" --width {{width}} --enabled {{enabled}} --note "{{note}}" --output "{{output_image}}" --argv "{{output_argv}}"',
                "parameter_schema": schema, "output_config": outputs, "is_default": 1,
            }],
        }, conn=self.conn, owner_user_id=None)
        action = apps_model.app_get(app_id, conn=self.conn, owner_user_id=None)["default_action"]
        return app_id, action

    def test_verified_outputs_and_literal_argv(self):
        app_id, action = self._create_generator()
        note = 'quotes " and & | $ stay literal'
        run = apps_model.create_app_run(
            app_id, action_id=action["app_action_id"],
            parameter_values={"width": 0, "enabled": False, "note": note},
            trigger_source="interactive", conn=self.conn, owner_user_id=None,
        )
        finished = apps_model.run_app_worker(run["app_run_id"], conn=self.conn)
        self.assertEqual(finished["status"], "Completed")
        outputs = apps_model.list_run_outputs(run["app_run_id"], conn=self.conn, owner_user_id=None)
        self.assertEqual([value["status"] for value in outputs], ["Verified", "Verified"])
        self.assertEqual(outputs[0]["detected_type"], "image/png")
        with open(outputs[1]["stored_path"], encoding="utf-8") as handle:
            argv = json.load(handle)
        self.assertIn(note, argv)
        self.assertIn("0", argv)
        self.assertIn("False", argv)

    def test_required_blank_default_can_be_displayed_but_not_submitted(self):
        schema = {"parameters": [{
            "name": "root_path", "label": "Root folder", "type": "folder",
            "required": True, "default": "",
        }]}
        normalized = apps_model.normalize_parameter_schema(schema)
        values, warnings = apps_model.reconcile_parameter_values(normalized, {})
        self.assertEqual(values, {"root_path": ""})
        self.assertEqual(warnings, [])
        with self.assertRaisesRegex(ValueError, "Root folder.*required"):
            apps_model.validate_parameter_values(normalized, values)

    def test_preferences_are_typed_isolated_and_only_interactive(self):
        app_id, action = self._create_generator()
        values = {"width": 0, "enabled": False, "note": ""}
        run = apps_model.create_app_run(app_id, action["app_action_id"], values, trigger_source="interactive", conn=self.conn)
        self.assertEqual(apps_model.get_action_preference(app_id, action["app_action_id"], conn=self.conn), values)
        apps_model.run_app_worker(run["app_run_id"], conn=self.conn)
        cli_run = apps_model.create_app_run(app_id, action["app_action_id"], {"width": 99, "enabled": True, "note": "cli"}, trigger_source="cli", conn=self.conn)
        self.assertEqual(apps_model.get_action_preference(app_id, action["app_action_id"], conn=self.conn), values)
        apps_model.run_app_worker(cli_run["app_run_id"], conn=self.conn)

    def test_active_run_guard_and_immutable_snapshot(self):
        app_id, action = self._create_generator()
        run = apps_model.create_app_run(app_id, action["app_action_id"], {"width": 3, "enabled": True, "note": "first"}, conn=self.conn)
        with self.assertRaisesRegex(ValueError, "active run"):
            apps_model.create_app_run(app_id, action["app_action_id"], {"width": 4, "enabled": True, "note": "second"}, conn=self.conn)
        item = apps_model.app_get(app_id, conn=self.conn, owner_user_id=None)
        changed = dict(item["actions"][0])
        changed["arguments"] = "-c \"raise SystemExit(9)\""
        changed["output_config_json"] = ""
        apps_model.set_app_actions(app_id, [changed], conn=self.conn, owner_user_id=None)
        self.conn.commit()
        finished = apps_model.run_app_worker(run["app_run_id"], conn=self.conn)
        self.assertEqual(finished["status"], "Completed")

    def test_missing_and_corrupt_required_output_fail_with_exit_zero(self):
        script = self._script("empty.py", "import pathlib, sys\npathlib.Path(sys.argv[1]).write_bytes(b'not png')\n")
        app_id = apps_model.create_app({
            "title": "Corrupt", "kind": "Script", "actions": [{
                "action_name": "Run", "action_type": "EXECUTABLE", "command": sys.executable,
                "arguments": f'"{script}" "{{output_image}}"',
                "output_config": {"outputs": [{"key": "image", "path": "{output_dir}/bad.png", "required": True, "preview": "image"}]},
                "is_default": 1,
            }],
        }, conn=self.conn, owner_user_id=None)
        run = apps_model.create_app_run(app_id, conn=self.conn)
        finished = apps_model.run_app_worker(run["app_run_id"], conn=self.conn)
        self.assertEqual(finished["status"], "Failed")
        self.assertEqual(finished["exit_code"], 0)
        self.assertIn("valid PNG", finished["error_message"])

    def test_status_and_output_routes_are_scoped_and_do_not_accept_paths(self):
        app_id, action = self._create_generator()
        run = apps_model.create_app_run(app_id, action["app_action_id"], {"width": 1, "enabled": True, "note": "web"}, conn=self.conn)
        apps_model.run_app_worker(run["app_run_id"], conn=self.conn)
        output = apps_model.list_run_outputs(run["app_run_id"], conn=self.conn, owner_user_id=None)[0]
        app = Flask(__name__)
        app.register_blueprint(apps_bp)
        client = app.test_client()
        response = client.get(f"/apps/run/{run['app_run_id']}/status")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["run"]["status"], "Completed")
        response = client.get(f"/apps/output/{output['app_run_output_id']}/file?preview=1&path=../../secret")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, "image/png")
        response.close()
        self.conn.execute(
            "UPDATE lp_app_run_output SET stored_path=? WHERE app_run_output_id=?",
            (os.path.join(self.tempdir.name, "outside.png"), output["app_run_output_id"]),
        )
        self.conn.commit()
        self.assertEqual(client.get(f"/apps/output/{output['app_run_output_id']}/file").status_code, 404)

    def test_fixed_output_requires_change_and_is_snapshotted(self):
        fixed = os.path.join(self.tempdir.name, "fixed.txt")
        with open(fixed, "w", encoding="utf-8") as handle:
            handle.write("old")
        noop = self._script("noop.py", "pass\n")
        config = {"outputs": [{"key": "fixed", "label": "Fixed", "path": fixed, "required": True, "preview": "text", "external": True}]}
        app_id = apps_model.create_app({"title": "Fixed unchanged", "kind": "Script", "actions": [{
            "action_name": "Run", "action_type": "EXECUTABLE", "command": sys.executable,
            "arguments": f'"{noop}"', "output_config": config, "is_default": 1,
        }]}, conn=self.conn, owner_user_id=None)
        run = apps_model.create_app_run(app_id, conn=self.conn)
        self.assertEqual(apps_model.run_app_worker(run["app_run_id"], conn=self.conn)["status"], "Failed")

        writer = self._script("writer.py", "import pathlib, sys\npathlib.Path(sys.argv[1]).write_text('new', encoding='utf-8')\n")
        app_id = apps_model.create_app({"title": "Fixed changed", "kind": "Script", "actions": [{
            "action_name": "Run", "action_type": "EXECUTABLE", "command": sys.executable,
            "arguments": f'"{writer}" "{{output_fixed}}"', "output_config": config, "is_default": 1,
        }]}, conn=self.conn, owner_user_id=None)
        run = apps_model.create_app_run(app_id, conn=self.conn)
        self.assertEqual(apps_model.run_app_worker(run["app_run_id"], conn=self.conn)["status"], "Completed")
        output = apps_model.list_run_outputs(run["app_run_id"], conn=self.conn, owner_user_id=None)[0]
        self.assertNotEqual(os.path.realpath(output["stored_path"]), os.path.realpath(fixed))
        self.assertTrue(os.path.realpath(output["stored_path"]).startswith(os.path.realpath(self.runs_dir)))

    def test_generated_html_is_download_only(self):
        script = self._script("html.py", "import pathlib, sys\npathlib.Path(sys.argv[1]).write_text('<script>alert(1)</script>', encoding='utf-8')\n")
        app_id = apps_model.create_app({"title": "HTML", "kind": "Script", "actions": [{
            "action_name": "Run", "action_type": "EXECUTABLE", "command": sys.executable,
            "arguments": f'"{script}" "{{output_page}}"',
            "output_config": {"outputs": [{"key": "page", "path": "{output_dir}/page.html", "required": True, "preview": "auto"}]},
            "is_default": 1,
        }]}, conn=self.conn, owner_user_id=None)
        run = apps_model.create_app_run(app_id, conn=self.conn)
        apps_model.run_app_worker(run["app_run_id"], conn=self.conn)
        output = apps_model.list_run_outputs(run["app_run_id"], conn=self.conn, owner_user_id=None)[0]
        self.assertFalse(output["is_image"])
        self.assertFalse(output["is_text"])
        app = Flask(__name__)
        app.register_blueprint(apps_bp)
        response = app.test_client().get(f"/apps/output/{output['app_run_output_id']}/file?preview=1")
        self.assertIn("attachment", response.headers.get("Content-Disposition", ""))
        response.close()


if __name__ == "__main__":
    unittest.main()
