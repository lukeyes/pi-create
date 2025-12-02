import sys
import time

from .roomba_comm import RoombaCommSerial
from .xbox_input import XBoxInput


class Application:
    def __init__(self):
        self.roomba = RoombaCommSerial(True)
        self.mInput = XBoxInput()
        self.m_isSetup = False

    def tryWait(self, milliseconds: int) -> bool:
        try:
            time.sleep(max(0.0, milliseconds) / 1000.0)
            return True
        except Exception:
            return False

    def tryConnect(self, port: str) -> bool:
        connected = self.roomba.connect(port)
        if not connected:
            self.roomba.disconnect()
            return False

        print(f"Port: {port}")
        self.roomba.startup()
        self.roomba.control()
        self.roomba.playNote(72, 10)  # C, test note
        self.roomba.pause(200)

        foundSensors = self.roomba.updateSensors()
        if foundSensors:
            return True

        self.roomba.disconnect()
        return False

    def tryFindRoomba(self) -> bool:
        ports = self.roomba.listPorts()
        for port in ports:
            print(f"Port: {port}")
            connected = self.tryConnect(port)
            if connected:
                break
        if self.roomba.connected():
            print("Connected")
        else:
            print("Disconnected")
        return self.roomba.connected()

    def updateRemote(self):
        if self.mInput.forward():
            print("Forward")
            self.roomba.goForward()
        elif self.mInput.backward():
            self.roomba.goBackward()
        elif self.mInput.left():
            self.roomba.spinLeft()
        elif self.mInput.right():
            self.roomba.spinRight()
        else:
            self.roomba.stop()

    def run(self):
        found = False
        while not found:
            found = self.tryFindRoomba()
            if not found:
                self.tryWait(2000)

        print("Roomba found!")
        self.tryWait(3000)
        self.roomba.playNote(90, 32)  # C7
        self.roomba.pause(200)

        self.tryWait(1000)
        self.roomba.playNote(50, 32)  # C1
        self.roomba.pause(200)

        print("Roomba started!")

        while True:
            if not self.m_isSetup:
                self.m_isSetup = self.mInput.setup()
                if not self.m_isSetup:
                    print("No set up")
                    self.tryWait(500)
                    continue

            if not self.mInput.poll():
                print("Could not poll")
                self.tryWait(10)
                continue

            self.updateRemote()
            self.tryWait(50)


def main(argv=None):
    print("Hello world")
    app = Application()
    app.run()


if __name__ == "__main__":
    main(sys.argv[1:])
