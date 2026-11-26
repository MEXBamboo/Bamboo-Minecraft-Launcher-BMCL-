from PySide6.QtWidgets import QApplication, QFileDialog
from PySide6.QtCore import QObject, Slot, Signal

class ShellBridge(QObject):
    downloadModRequested = Signal(str)

    @Slot(result=str)
    def openDirectoryDialog(self):
        dialog = QFileDialog()
        dialog.setFileMode(QFileDialog.Directory)
        if dialog.exec():
            return dialog.selectedFiles()[0]
        return ""

    @Slot(result=str)
    def openImageDialog(self):
        dialog = QFileDialog()
        dialog.setNameFilter("Images (*.png *.jpg *.jpeg *.gif)")
        dialog.setFileMode(QFileDialog.ExistingFile)
        if dialog.exec():
            return dialog.selectedFiles()[0]
        return ""

    @Slot(result=str)
    def openFileDialog(self):
        dialog = QFileDialog()
        dialog.setFileMode(QFileDialog.ExistingFile)
        if dialog.exec():
            return dialog.selectedFiles()[0]
        return ""

    @Slot(str)
    def downloadMod(self, channel):
        self.downloadModRequested.emit(channel)

    @Slot()
    def quitApp(self):
        QApplication.quit()

bridge = ShellBridge()