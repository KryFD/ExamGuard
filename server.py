import zmq
from PySide6.QtCore import QRect, QCoreApplication, Qt, QThread, Signal, QObject, QRunnable, Slot, QThreadPool, QPoint, \
    QSize, QMargins
from PySide6.QtGui import QFont, QPixmap, QImage, QIcon, QPalette
from PySide6.QtWidgets import *

from datetime import datetime

import cv2
import imagezmq

class PCFrame(QWidget):
    def __init__(self, hostname, video, warning):
        super().__init__()
        self.hostnameLabel = QLabel(hostname, alignment=Qt.AlignCenter)
        self.warningLabel = QLabel(warning, alignment=Qt.AlignCenter)
        self.button = QToolButton(icon=QIcon.fromTheme('document-save'))

        layout = QGridLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(1)
        layout.addWidget(video)
        layout.addWidget(self.hostnameLabel)
        layout.addWidget(self.warningLabel)
        layout.addWidget(self.button, 0, 1, 2, 1, alignment=Qt.AlignmentFlag.AlignTop)

        self.setFixedSize(layout.sizeHint())

class FlowContainer(QListWidget):
    def __init__(self):
        super().__init__()
        # make it look like a normal scroll area
        self.viewport().setBackgroundRole(QPalette.ColorRole.Window)
        # display items from left to right, instead of top to bottom
        self.setFlow(self.Flow.LeftToRight)
        # wrap items that don't fit the width of the viewport
        # similar to self.setViewMode(self.IconMode)
        self.setWrapping(True)
        # prevent user repositioning
        self.setMovement(self.Movement.Static)
        # always re-layout items when the view is resized
        self.setResizeMode(self.ResizeMode.Adjust)

        self.setHorizontalScrollMode(self.ScrollMode.ScrollPerPixel)
        self.setVerticalScrollMode(self.ScrollMode.ScrollPerPixel)
        self.setSpacing(4)

    def addPC(self, hostname, video, warning):
        item = QListWidgetItem(hostname)
        item.setFlags(item.flags() & ~(Qt.ItemFlag.ItemIsSelectable|Qt.ItemFlag.ItemIsEnabled))
        self.addItem(item)
        frame = PCFrame(hostname, video, warning)
        item.setSizeHint(frame.sizeHint())
        self.setItemWidget(item, frame)

print("Starting Server...")

image_hub = imagezmq.ImageHub()

def decomp_img(img):
    decimg = cv2.imdecode(img, 1)
    return decimg


lastActive = {}
clientImages = {}
clientImagesWidget = {}
clientWarningText = {}
connectedClients = []

print("Server Started....")

class ServerWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.centralwidget = None
        self.layout = None
        self.threadpool = None

    def setupUi(self, MainWindow):
        MainWindow.setObjectName("MainWindow")
        MainWindow.setWindowTitle("ExamGuard Server")
        MainWindow.resize(1201, 751)
        self.pclist = FlowContainer()
        self.centralwidget = QWidget(MainWindow)

        self.layout = QVBoxLayout()

        self.threadpool = QThreadPool()
        server_worker = ServerWorker()
        server_worker.signals.updateImageFeed.connect(self.setVideoFeed)
        self.threadpool.start(server_worker)
        self.layout.addWidget(self.pclist)
        self.centralwidget.setLayout(self.layout)
        MainWindow.setCentralWidget(self.centralwidget)

    def setVideoFeed(self, clientName):
        if clientName not in connectedClients:
            VideoFeed = QLabel("")
            VideoFeed.setGeometry(QRect(670, 30, 481, 371))
            VideoFeed.setPixmap(QPixmap.fromImage(clientImages[clientName]))
            # self.layout.addWidget(VideoFeed)
            self.pclist.addPC(clientName, video=VideoFeed, warning=clientWarningText[clientName])
            clientImagesWidget[clientName] = VideoFeed
            connectedClients.append(clientName)
        clientImagesWidget[clientName].setPixmap(QPixmap.fromImage(clientImages[clientName]))


class ServerWorkerSignals(QObject):
    updateImageFeed = Signal(str)


class ServerWorker(QRunnable):
    def __init__(self):
        super(ServerWorker, self).__init__()

        self.signals = ServerWorkerSignals()

    @Slot()
    def run(self):
        while True:
            rpi_name, image = image_hub.recv_image()
            image_hub.send_reply(b'OK')
            if rpi_name not in lastActive.keys():
                print("[INFO] receiving data from {}...".format(rpi_name))

            decomp = decomp_img(image)
            convert_to_qt = QImage(decomp.data, decomp.shape[1], decomp.shape[0], QImage.Format.Format_BGR888)
            pic = convert_to_qt.scaled(640, 480, Qt.AspectRatioMode.KeepAspectRatio)

            # message = socket.recv()
            # clientWarningText[rpi_name] = message
            clientWarningText[rpi_name] = ""

            lastActive[rpi_name] = datetime.now()
            clientImages[rpi_name] = pic
            self.signals.updateImageFeed.emit(rpi_name)


if __name__ == "__main__":
    import sys
    app = QApplication(sys.argv)
    AppMainWindow = QMainWindow()
    ui = ServerWindow()
    ui.setupUi(AppMainWindow)
    AppMainWindow.show()
    sys.exit(app.exec_())
