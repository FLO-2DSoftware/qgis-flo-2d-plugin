# -*- coding: utf-8 -*-

# FLO-2D Preprocessor tools for QGIS
# Copyright © 2021 Lutra Consulting for FLO-2D

# This program is free software; you can redistribute it and/or
# modify it under the terms of the GNU General Public License
# as published by the Free Software Foundation; either version 2
# of the License, or (at your option) any later version

import os

from PyQt5.QtWidgets import QMessageBox
from qgis.PyQt.QtCore import QSettings, Qt
from qgis.PyQt.QtWidgets import QApplication, QFileDialog

from ..flo2d_tools.flopro_tools import FLOPROExecutor
from ..user_communication import UserCommunication
from .ui_utils import load_ui
from ..utils import qt_window_flag, get_flo2dpro_version
from ..flo2d_compatibility import EngineCompatibility, FLO2009, FLOPRO

uiDialog, qtBaseClass = load_ui("flopro")


class ExternalProgramFLO2D(qtBaseClass, uiDialog):
    def __init__(self, iface, title, gutils, f2d_widget, lyrs, flo2d):
        qtBaseClass.__init__(self, iface.mainWindow())
        uiDialog.__init__(self)
        self.setupUi(self)
        self.setWindowFlags(qt_window_flag("Dialog") | qt_window_flag("Tool"))
        self.iface = iface
        self.gutils = gutils
        self.f2d_widget = f2d_widget
        self.lyrs = lyrs
        self.flo2d = flo2d
        self.uc = UserCommunication(iface, "FLO-2D")
        self.flo2d_browse.clicked.connect(self.get_flo2d_dir)
        self.project_browse.clicked.connect(self.get_project_dir)
        self.debug_run_btn.clicked.connect(self.debug_run)
        self.set_previous_paths(title)

        engine = None
        if self.gutils:
            engine = self.flo2d.compat.engine
        if engine is None:
            project_dir = self.project_le.text()
        self.project_2009_chk.setChecked(self.flo2d.compat.is_flo2009)
        self.project_2009_chk.toggled.connect(self.on_engine_changed)
        self.buttonBox.accepted.connect(self.save_settings)

    def set_previous_paths(self, title):
        self.setWindowTitle(title)
        s = QSettings()
        if self.flo2d.compat.is_flo2009:
            flo2d_dir = self.find_flo2009_directory()
        else:
            flo2d_dir = self.find_flopro_directory()
        project_dir = s.value("FLO-2D/lastGdsDir", "")
        self.flo2d_le.setText(flo2d_dir)
        self.project_le.setText(project_dir)

    def get_flo2d_dir(self):
        s = QSettings()
        flo2d_dir = QFileDialog.getExistingDirectory(
            None, "Select FLO-2D program folder", directory=self.flo2d_le.text()
        )
        if not flo2d_dir:
            return
        self.flo2d_le.setText(flo2d_dir)
        s.setValue("FLO-2D/last_flopro", flo2d_dir)

    def detect_project_folder_engine(self, project_dir):
        """Detect the FLO-2D engine from the project folder contents."""
        if not os.path.isdir(project_dir):
            return FLOPRO
        has_2009_grid = (os.path.isfile(os.path.join(project_dir, "CADPTS.DAT")) and os.path.isfile(os.path.join(project_dir, "FPLAIN.DAT")))
        has_pro_grid = (os.path.isfile(os.path.join(project_dir, "TOPO.DAT")) and os.path.isfile(os.path.join(project_dir, "MANNINGS_N.DAT")))
        has_hdf5 = (os.path.isfile(os.path.join(project_dir, "Input.hdf5")) or os.path.isfile(os.path.join(project_dir, "input.hdf5")))
        if has_2009_grid and not has_pro_grid:
            return FLO2009
        if has_pro_grid or has_hdf5:
            return FLOPRO
        # Invalid or unrecognized project folder: default to PRO.
        return FLOPRO

    def get_project_dir(self):
        s = QSettings()
        project_dir = QFileDialog.getExistingDirectory(None, "Select FLO-2D project folder", directory=self.project_le.text())
        if not project_dir:
            return
        self.project_le.setText(project_dir)

        # Update only the Run menu label based on the selected folder.
        self.flo2d.update_run_engine_action_from_folder(project_dir)

        s.setValue("FLO-2D/lastGdsDir", project_dir)

    def get_parameters(self):
        return self.flo2d_le.text(), self.project_le.text()

    def find_flopro_directory(self):
        """Find the FLO-2D PRO installation directory"""
        s = QSettings()
        # Check the previously saved installation path first
        saved_dir = s.value("FLO-2D/last_flopro", "")
        if saved_dir and os.path.isfile(os.path.join(saved_dir, "FLOPRO.exe")):
            return saved_dir
        # Check common installation locations.
        candidates = [
            r"C:\Program Files (x86)\FLO-2D PRO",
            r"C:\Program Files\FLO-2D PRO",
            r"C:\FLO-2D PRO",
        ]
        for directory in candidates:
            if os.path.isfile(os.path.join(directory, "FLOPRO.exe")):
                return directory
        return ""

    def find_flo2009_directory(self):
        """Find the FLO-2D 2009 installation directory."""
        s = QSettings()
        # Check the previously saved installation directory first.
        saved_dir = s.value("FLO-2D/last_flopro", "")
        candidates = [
            saved_dir,
            r"C:\Program Files (x86)\FLO-2D",
            r"C:\Program Files\FLO-2D",
            r"C:\FLO-2D",
        ]
        for directory in candidates:
            if directory and os.path.isfile(os.path.join(directory, "FLO.EXE")):
                return directory
        return ""

    def on_engine_changed(self, is_2009):
        """Automatically locate the executable for the selected engine."""
        if is_2009:
            flo2d_dir = self.find_flo2009_directory()
            engine_name = "FLO-2D 2009"
            executable = "FLO.EXE"
        else:
            flo2d_dir  = self.find_flopro_directory()
            engine_name = "FLO-2D PRO"
            executable = "FLOPRO.EXE or FLOPRO_Demo.exe"
        self.flo2d_le.setText(flo2d_dir)
        if flo2d_dir:
            QMessageBox.information(
                self,
                "FLO-2D Installation Changed",
                f"The selected engine has changed to {engine_name}.\n\n"
                f"The FLO-2D Folder has automatically been updated to: {flo2d_dir}"
            )
        else:
            QMessageBox.warning(
                self,
                "FLO-2D Installation Not Found",
                f"Could not automaticallu locate {engine_name}.\n\n"
                f"Please browse and select the folder containing {executable}."
            )
        # Debug Run uses the FLO-2D PRO executor.
        self.debug_run_btn.setEnabled(not is_2009)

    def debug_run(self):
        try:
            flo2d_dir = self.flo2d_le.text()
            if os.path.isfile(flo2d_dir + r"\FLOPRO.exe"):
                self.uc.log_info("Running FLOPRO.exe in DEBUG mode!")
                self.uc.bar_info("Running FLOPRO.exe in DEBUG mode!")
                program = "FLOPRO.exe"
            elif os.path.isfile(flo2d_dir + r"\FLOPRO_Demo.exe"):
                self.uc.log_info("Running FLOPRO_Demo.exe in DEBUG mode!")
                self.uc.bar_info("Running FLOPRO_Demo.exe in DEBUG mode!")
                program = "FLOPRO_Demo.exe"
            else:
                self.uc.bar_warn("Program FLOPRO.exe or FLOPRO_Demo.exe is not in directory: " + flo2d_dir)
                self.uc.log_info("Program FLOPRO.exe or FLOPRO_Demo.exe is not in directory:\n\n" + flo2d_dir)
                return

            project_dir = self.project_le.text()
            contDAT = os.path.join(project_dir, "CONT.DAT")
            inputHDF5 = os.path.join(project_dir, "Input.hdf5")

            if os.path.exists(inputHDF5):
                self.uc.bar_warn("DEBUG mode is not available on Input.HDF5!")
                self.uc.log_info("DEBUG mode is not available on Input.HDF5!")
                return

            if not os.path.exists(contDAT):
                self.uc.bar_warn("CONT.DAT is not in project directory: " + project_dir)
                self.uc.log_info("CONT.DAT is not in project directory:\n\n" + project_dir)
                return

            debugDAT = os.path.join(project_dir, "QGISDEBUG.DAT")
            with open(debugDAT, "w") as f:
                f.write("")
            debug_simulation = FLOPROExecutor(self.iface, flo2d_dir, project_dir, program)
            return_code = debug_simulation.perform()
            self.uc.bar_info("FLO-2D PRO DEBUG simulation completed!")
            self.uc.log_info("FLO-2D PRO DEBUG simulation completed!")

        except Exception as e:
            QApplication.restoreOverrideCursor()
            self.uc.show_error("DEBUG run failed!\n", e)
            self.uc.bar_error("DEBUG run failed!")

        finally:
            self.close()


    def save_settings(self):
        """
        Function to save the settings in the flopro dialog
        """
        flo2d_executable_found = False
    
        engine = FLO2009 if self.project_2009_chk.isChecked() else FLOPRO
        self.flo2d.compat.set_engine(engine)
        self.flo2d.update_quick_run_action()
        if self.gutils and engine == FLOPRO:
            self.gutils.execute("DELETE FROM metadata WHERE name = ?;", ("ENGINE_SELECTED",))
    
        # Enable or disable actions based on the (manually) selected engine.
        enabled = not self.project_2009_chk.isChecked()
        self.flo2d.set_export_inp_enabled(enabled)
        self.flo2d.set_export_hdf5_enabled(enabled)
        self.flo2d.set_run_florunner_enabled(enabled)
    
        # Project is loaded
        if self.gutils:
            flo2d_dir, project_dir = self.get_parameters()
            s = QSettings()
            s.setValue("FLO-2D/lastGdsDir", project_dir)
            s.setValue("FLO-2D/last_flopro", flo2d_dir)
            if self.f2d_widget:
                self.f2d_widget.setup_project_folder()
    
            if project_dir != "" and flo2d_dir != "":
                s.setValue("FLO-2D/run_settings", True)
    
                flopro_dir = s.value("FLO-2D/last_flopro")
                flo2d_v = "FLOPRO not found"
    
                if engine == FLO2009:
                    flo2d_executable_found = os.path.isfile(os.path.join(flopro_dir, "FLO.EXE"))
                    flo2d_v = "FLO-2D 2009" if flo2d_executable_found else "FLO-2D 2009 not found"
    
                else:
                    # Check for FLOPRO.exe
                    if os.path.isfile(os.path.join(flopro_dir, "FLOPRO.exe")):
                        flo2d_executable_found = True
                        flo2d_v = get_flo2dpro_version(os.path.join(flopro_dir, "FLOPRO.exe"))
    
                    # Check for FLOPRO_Demo.exe
                    elif os.path.isfile(os.path.join(flopro_dir, "FLOPRO_Demo.exe")):
                        flo2d_executable_found = True
                        flo2d_v = get_flo2dpro_version(os.path.join(flopro_dir, "FLOPRO_Demo.exe"))
    
                self.gutils.set_metadata_par("FLO-2D_V", flo2d_v)
    
        # Project not loaded
        else:
            flo2d_dir, project_dir = self.get_parameters()
            s = QSettings()
            s.setValue("FLO-2D/lastGdsDir", project_dir)
            s.setValue("FLO-2D/last_flopro", flo2d_dir)
    
            if self.f2d_widget:
                self.f2d_widget.setup_project_folder()
    
            if project_dir != "" or flo2d_dir != "":
                s.setValue("FLO-2D/run_settings", True)
    
                flopro_dir = s.value("FLO-2D/last_flopro")
    
                if engine == FLO2009:
                    flo2d_executable_found = os.path.isfile(os.path.join(flopro_dir, "FLO.EXE"))
    
                else:
                    # Check for FLOPRO.exe
                    if os.path.isfile(os.path.join(flopro_dir, "FLOPRO.exe")):
                        flo2d_executable_found = True
    
                    # Check for FLOPRO_Demo.exe
                    elif os.path.isfile(os.path.join(flopro_dir, "FLOPRO_Demo.exe")):
                        flo2d_executable_found = True
    
        if flo2d_executable_found:
            self.uc.bar_info("Run Settings saved!")
            self.uc.log_info(f"Run Settings saved!\nProject Folder: {project_dir}\nFLO-2D Folder: {flo2d_dir}")
        else:
            executable = "FLO.EXE" if engine == FLO2009 else "FLOPRO.exe or FLOPRO_Demo.exe"
            self.uc.bar_warn(f"Run Settings saved! No {executable} found, check your FLO-2D installation folder!")
            self.uc.log_info(
                f"Run Settings saved! No {executable} found, check your FLO-2D installation "
                f"folder!\nProject Folder: {project_dir}\nFLO-2D Folder: {flo2d_dir}"
            )
    
