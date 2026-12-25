"""Lossless PNG export with an explicit destination and overwrite check."""

from pathlib import Path

from PyQt5.QtCore import QIODevice, QSaveFile, QStandardPaths
from PyQt5.QtGui import QImageWriter
from PyQt5.QtWidgets import QDialog, QFileDialog, QMessageBox


def picture_folder():
    location = QStandardPaths.writableLocation(QStandardPaths.PicturesLocation)
    return Path(location) if location and Path(location).is_dir() else Path.home()


def suggest_path(folder, when):
    stem = when.strftime("Screenshot_%Y-%m-%d_%H-%M-%S")
    candidate = folder / (stem + ".png")
    suffix = 1
    while candidate.exists() or candidate.is_symlink():
        suffix += 1
        candidate = folder / f"{stem}_{suffix}.png"
    return candidate


def png_path(name):
    path = Path(name)
    return path if path.suffix.lower() == ".png" else path.with_name(path.name + ".png")


def choose_path(parent, initial):
    # Use Qt's own English buttons regardless of the desktop's language.
    chooser = QFileDialog(parent)
    chooser.setOption(QFileDialog.DontUseNativeDialog)
    chooser.setOption(QFileDialog.DontConfirmOverwrite)
    chooser.setWindowTitle("Save screenshot")
    chooser.setFileMode(QFileDialog.AnyFile)
    chooser.setAcceptMode(QFileDialog.AcceptSave)
    chooser.setNameFilter("PNG image (*.png)")
    chooser.setDefaultSuffix("png")
    chooser.setDirectory(str(initial.parent))
    chooser.selectFile(initial.name)
    chooser.setLabelText(QFileDialog.Accept, "Save")
    chooser.setLabelText(QFileDialog.Reject, "Cancel")
    try:
        return _confirm_path(parent, chooser)
    finally:
        chooser.deleteLater()


def _confirm_path(parent, chooser):
    while chooser.exec_() == QDialog.Accepted:
        path = png_path(chooser.selectedFiles()[0])
        if not path.exists() and not path.is_symlink():
            return path
        answer = QMessageBox.question(
            parent, "Replace file?", f'“{path.name}” already exists. Replace it?',
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if answer == QMessageBox.Yes:
            return path
    return None


def write_png(path, image):
    output = QSaveFile(str(path))
    if not output.open(QIODevice.WriteOnly):
        raise OSError(output.errorString())
    writer = QImageWriter(output, b"png")
    if not writer.write(image):
        output.cancelWriting()
        raise OSError(writer.errorString())
    if not output.commit():
        raise OSError(output.errorString())
