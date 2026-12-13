import unittest
import unittest.mock
import tempfile
import shutil
import json
import os
import sys

# Add parent directory to sys.path so we can import mcl_launcher package
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from mcl_launcher import config
from mcl_launcher import metadata_repair
from mcl_launcher import instance_manager
from mcl_launcher.cli import get_version_tuple

class TestMCLLauncher(unittest.TestCase):
    def setUp(self):
        # Create a temp directory for mocking the filesystem
        self.test_dir = tempfile.mkdtemp()
        
    def tearDown(self):
        # Clean up temp directory after tests complete
        shutil.rmtree(self.test_dir)
        
    def test_metadata_repair(self):
        # 1. Create a mock versions directory and a malformed JSON file
        versions_dir = os.path.join(self.test_dir, "versions", "TestVer")
        os.makedirs(versions_dir)
        json_path = os.path.join(versions_dir, "TestVer.json")
        
        malformed_data = {
            "javaVersion": {
                "component": "java-runtime-alpha",
                "majorVersion": "21"  # String representation instead of integer!
            }
        }
        with open(json_path, "w") as f:
            json.dump(malformed_data, f)
            
        # 2. Run the auto-healer repair function
        repaired = metadata_repair.repair_version_metadata("TestVer", self.test_dir)
        self.assertTrue(repaired)
        
        # 3. Verify JSON was corrected in-place to an integer
        with open(json_path, "r") as f:
            data = json.load(f)
        self.assertEqual(data["javaVersion"]["majorVersion"], 21)
        self.assertIsInstance(data["javaVersion"]["majorVersion"], int)
        
    def test_instance_manager(self):
        settings = {
            "isolate_instances": True,
            "isolate_saves": True,
            "isolate_resourcepacks": True
        }
        # Prepare mock instance sandbox
        instance_dir = instance_manager.prepare_instance("TestVer", settings, self.test_dir)
        
        # Verify that mods and config folders are correctly initialized inside the sandbox
        self.assertTrue(os.path.isdir(os.path.join(instance_dir, "mods")))
        self.assertTrue(os.path.isdir(os.path.join(instance_dir, "config")))
        
        # Since isolate_saves is True, it should not link a global saves folder
        self.assertFalse(os.path.exists(os.path.join(instance_dir, "saves")))

    def test_chronological_sorting(self):
        """
        WHY WE TEST CHRONOLOGICAL SORTING:
        To verify that diverse and complex mod-loader folder names are sorted accurately
        from newest/latest release down to the oldest. This ensures the user always sees
        their most modern installations at the top of the TUI launcher, maintaining peak UX.
        """
        versions = [
            "Forge 1.8.9",
            "fabric-1.20.1-0.19.3",
            "1.21.4",
            "Fabric 1.21.4",
            "fabric-26.2-0.19.3"
        ]
        
        # Sort using get_version_tuple key
        sorted_versions = sorted(versions, key=get_version_tuple, reverse=True)
        
        # Expected order (26.2 -> 1.21.4 -> 1.21.4 -> 1.20.1 -> 1.8.9)
        self.assertEqual(sorted_versions[0], "fabric-26.2-0.19.3")
        self.assertTrue(sorted_versions[1] in ("1.21.4", "Fabric 1.21.4"))
        self.assertTrue(sorted_versions[2] in ("1.21.4", "Fabric 1.21.4"))
        self.assertEqual(sorted_versions[3], "fabric-1.20.1-0.19.3")
        self.assertEqual(sorted_versions[4], "Forge 1.8.9")

    def test_config_auto_healing(self):
        """
        WHY WE TEST CONFIG AUTO-HEALING:
        To verify that if settings.json is in a malformed or corrupt state (such as 
        having tuples/lists from raw transition outputs instead of plain strings),
        the get_local_versions loader automatically cleans and flattens it on startup.
        This provides exceptionally resilient, crash-free execution.
        """
        from mcl_launcher.cli import get_local_versions
        
        malformed_settings = {
            "username": "Player",
            "last_played_version": ["background", "fabric:26.1.2"],
            "explicitly_installed": [
                "fabric:26.1.2",
                ["background", "fabric:26.1.2"]
            ]
        }
        
        # We call get_local_versions. It should run the sanitization block and heal settings in-place!
        get_local_versions(self.test_dir, malformed_settings)
        
        # Verify explicitly_installed is cleaned, flattened and de-duplicated into one dict entry
        self.assertEqual(
            malformed_settings["explicitly_installed"],
            [{"name": "fabric:26.1.2", "version": "fabric:26.1.2", "id": "fabric_26.1.2"}],
        )
        # Verify last_played_version is cleaned to a string
        self.assertEqual(malformed_settings["last_played_version"], "fabric:26.1.2")

    @unittest.mock.patch('mcl_launcher.tui.read_key')
    @unittest.mock.patch('mcl_launcher.tui.os.system')
    def test_tui_navigation_and_quit(self, mock_system, mock_read_key):
        """
        Verify that run_tui loop functions perfectly when navigating up/down
        and then quitting, ensuring that render_split_pane returns a correct viewport value
        and does not cause TypeError crashes.
        """
        from mcl_launcher.tui import run_tui
        import unittest.mock
        # Simulate pressing Up, Down, and then Quit
        mock_read_key.side_effect = ['up', 'down', 'quit']
        
        local_versions = ["1.21.4", "fabric:1.20.1"]
        settings = {"username": "test_user"}
        save_callback = lambda s: None
        
        # This will execute the loop three times and return None when 'quit' is hit
        result = run_tui(local_versions, settings, save_callback)
        self.assertIsNone(result)

if __name__ == "__main__":
    unittest.main()
