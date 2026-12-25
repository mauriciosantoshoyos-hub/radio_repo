"""The live control panel: every common action one click away, with live status (see spec: Live panel)."""

from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ws1040.core import objects as o
from ws1040.core import panel as P
from ws1040.core import remote
from ws1040.core.freq import units_to_mhz
from ws1040.core.result import Err, Result
from ws1040.shell.serialport import OpenPort, SerialPort
from ws1040.ui.device import Led, RemoteWorker
from ws1040.ui.pages import Page


class LivePanelPage(Page):
    """Live status and one-click controls for a connected scanner."""

    started = Signal()

    def __init__(self, port: Callable[[], str], image: Callable[[], bytes]) -> None:
        """Build the panel.

        Args:
            port: Returns the port chosen in the toolbar.
            image: Returns the memory open in the app (to name what is playing and list channels).
        """
        super().__init__(
            "Live panel",
            "Control the connected scanner with one click: no digging through menus. "
            "Each button presses the scanner's own keys for you.",
            scroll=True,
        )
        self._port, self._image = port, image
        self.worker: RemoteWorker | None = None
        self._retiring: list[RemoteWorker] = []  # stopped workers still finishing
        self.opener: Callable[[str], Result[OpenPort]] = SerialPort.open  # tests swap in a fake
        self.buttons: list[QPushButton] = []

        top = QHBoxLayout()
        self.toggle = QPushButton("Connect")
        self.toggle.setObjectName("primary")
        self.toggle.clicked.connect(self._toggle)
        self.state = QLabel("Not connected")
        self.state.setObjectName("subtitle")
        top.addWidget(self.toggle)
        top.addWidget(self.state, 1)
        self.box.addLayout(top)

        self.box.addWidget(self._status_box())
        self.box.addWidget(self._actions_box())
        row = QHBoxLayout()
        row.addWidget(self._lists_box(), 1)
        row.addWidget(self._tune_box(), 1)
        self.box.addLayout(row)
        limits = QGroupBox("Not possible over the cable")
        lv = QVBoxLayout(limits)
        for line in P.NOT_REMOTE:
            label = QLabel("• " + line)
            label.setWordWrap(True)
            label.setObjectName("muted")
            lv.addWidget(label)
        self.box.addWidget(limits)
        self.box.addStretch(1)
        self._enable(False)

    # ---- building -------------------------------------------------------------

    def _status_box(self) -> QGroupBox:
        """Return the live status box."""
        box = QGroupBox("Now")
        grid = QGridLayout(box)
        self.freq = QLabel("—")
        self.freq.setObjectName("cardvalue")
        self.name = QLabel("")
        self.name.setObjectName("title")
        self.mode = QLabel("")
        self.mode.setObjectName("subtitle")
        self.screen_line = QLabel("")
        self.screen_line.setObjectName("muted")
        self.signal = QProgressBar()
        self.signal.setRange(0, 100)
        self.signal.setFormat("Signal %p%")
        self.flags = QLabel("")
        self.battery = QLabel("")
        self.led = Led()
        grid.addWidget(self.freq, 0, 0)
        grid.addWidget(self.led, 0, 1, Qt.AlignmentFlag.AlignRight)
        grid.addWidget(self.name, 1, 0, 1, 2)
        grid.addWidget(self.mode, 2, 0, 1, 2)
        grid.addWidget(self.signal, 3, 0, 1, 2)
        grid.addWidget(self.flags, 4, 0)
        grid.addWidget(self.battery, 4, 1, Qt.AlignmentFlag.AlignRight)
        grid.addWidget(self.screen_line, 5, 0, 1, 2)
        return box

    def _actions_box(self) -> QWidget:
        """Return the grouped one-click action buttons."""
        holder = QWidget()
        row = QHBoxLayout(holder)
        row.setContentsMargins(0, 0, 0, 0)
        groups: dict[str, QVBoxLayout] = {}
        for act in P.ACTIONS:
            if act.group not in groups:
                box = QGroupBox(act.group)
                groups[act.group] = QVBoxLayout(box)
                row.addWidget(box, 1)
            button = QPushButton(act.label)
            button.setToolTip(f"{act.help}\nKeys: {' then '.join(act.keys)}")
            button.clicked.connect(lambda _=False, keys=act.keys: self.send(keys))
            self.buttons.append(button)
            groups[act.group].addWidget(button)
        for layout in groups.values():
            layout.addStretch(1)
        return holder

    def _lists_box(self) -> QGroupBox:
        """Return the scan list switches."""
        box = QGroupBox("Scan lists (switch while scanning)")
        grid = QGridLayout(box)
        for n in range(1, 21):
            keys = P.list_keys(n)
            if isinstance(keys, Err):
                continue
            button = QPushButton(str(n))
            button.setObjectName("chip")
            button.setToolTip(f"Switch scan list {n} on or off. Keys: {' then '.join(keys)}")
            button.clicked.connect(lambda _=False, k=keys: self.send(k))
            self.buttons.append(button)
            grid.addWidget(button, (n - 1) // 10, (n - 1) % 10)
        hint = QLabel("Press Scan first. The scanner's screen shows a square for each list that is off.")
        hint.setWordWrap(True)
        hint.setObjectName("muted")
        grid.addWidget(hint, 2, 0, 1, 10)
        return box

    def _tune_box(self) -> QGroupBox:
        """Return the go-to-frequency box and the channel list."""
        box = QGroupBox("Go to a frequency")
        v = QVBoxLayout(box)
        row = QHBoxLayout()
        self.entry = QLineEdit()
        self.entry.setPlaceholderText("MHz, such as 154.430")
        self.entry.returnPressed.connect(lambda: self._tune(self.entry.text()))
        go = QPushButton("Listen")
        go.clicked.connect(lambda: self._tune(self.entry.text()))
        self.buttons.append(go)
        row.addWidget(self.entry, 1)
        row.addWidget(go)
        v.addLayout(row)
        self.channels = QListWidget()
        self.channels.setMaximumHeight(150)
        self.channels.itemDoubleClicked.connect(self._tune_item)
        v.addWidget(QLabel("Or double-click one of your channels:"))
        v.addWidget(self.channels)
        self.tune_note = QLabel("Uses the scanner's Tune mode, in the mode (AM/FM/NFM) Tune last used.")
        self.tune_note.setWordWrap(True)
        self.tune_note.setObjectName("muted")
        v.addWidget(self.tune_note)
        return box

    # ---- state ------------------------------------------------------------------

    def refresh(self, image: bytes) -> None:
        """List the open memory's channels for one-click tuning."""
        super().refresh(image)
        self.channels.clear()
        for x in o.of_kind(o.things(image), o.ObjKind.CHANNEL):
            mhz = units_to_mhz(int.from_bytes(x.stream[0x1A:0x1D], "little"))
            name = x.stream[4:20].decode("ascii", "replace").strip()
            item = QListWidgetItem(f"{mhz}  {name}")
            item.setData(Qt.ItemDataRole.UserRole, mhz)
            self.channels.addItem(item)

    def running(self) -> bool:
        """Return True while the panel holds the port."""
        return self.worker is not None

    def _enable(self, on: bool) -> None:
        """Enable or disable every control button.

        Args:
            on: True when connected.
        """
        for b in self.buttons:
            b.setEnabled(on)

    def stop(self) -> None:
        """Disconnect and free the port."""
        if self.worker:
            self.worker.stop()
            if not self.worker.wait(3000):
                self._retiring.append(self.worker)  # dropping a running QThread aborts the app
            self.worker = None
        self.toggle.setText("Connect")
        self.state.setText("Not connected")
        self._enable(False)

    def _toggle(self) -> None:
        """Connect or disconnect."""
        if self.worker:
            self.stop()
            return
        path = self._port()
        if not path:
            self.state.setText("Pick the scanner's port in the toolbar first.")
            return
        self.started.emit()
        self.worker = RemoteWorker(path, self.opener)
        self.worker.polled.connect(self._show, Qt.ConnectionType.QueuedConnection)
        self.worker.failed.connect(self.state.setText, Qt.ConnectionType.QueuedConnection)
        self.worker.ended.connect(self._ended, Qt.ConnectionType.QueuedConnection)
        self.worker.start()
        self.toggle.setText("Disconnect")
        self.state.setText("Connecting…")
        self._enable(True)

    def _ended(self, message: str) -> None:
        """Clean up after the link stopped for good, and say why.

        Args:
            message: The reason, such as the cable being unplugged.
        """
        self.stop()
        self.state.setText(message)

    def send(self, keys: tuple[str, ...]) -> None:
        """Press a key sequence on the scanner.

        Args:
            keys: Names from remote.KEYS.
        """
        if self.worker and P.valid(keys):
            self.worker.sequence(keys)

    def _tune(self, text: str) -> None:
        """Tune to a typed frequency.

        Args:
            text: MHz.
        """
        keys = P.tune_keys(text)
        if isinstance(keys, Err):
            self.tune_note.setText(keys.msg)
            return
        self.tune_note.setText("Uses the scanner's Tune mode, in the mode (AM/FM/NFM) Tune last used.")
        self.send(keys)

    def _tune_item(self, item: QListWidgetItem) -> None:
        """Tune to a double-clicked channel.

        Args:
            item: The channel's row.
        """
        self._tune(str(item.data(Qt.ItemDataRole.UserRole)))

    def _show(self, status: object, screen: object) -> None:
        """Show one poll.

        Args:
            status: A remote.Status or None.
            screen: A remote.Screen or None.
        """
        if isinstance(status, remote.Status):
            self.state.setText("Connected")
            self.freq.setText(f"{status.freq_hz / 1e6:.4f} MHz" if status.freq_hz else "—")
            channel = P.channel_at(self._image(), status.freq_hz)
            self.name.setText(channel.stream[4:20].decode("ascii", "replace").strip() if channel else "")
            mode = remote.MODES[status.mode] if status.mode >= 0 else "Unknown"
            self.mode.setText(f"Mode: {mode}")
            self.signal.setValue(P.signal_percent(status.rssi) if status.signal else 0)
            flags = [n for n, on in (("Receiving", status.squelch_open), ("Digital", status.digital),
                                     ("Tone matched", status.tone)) if on]
            self.flags.setText("  ·  ".join(flags) or "Quiet")
            self.battery.setText("External power" if status.external_power else f"Battery reading {status.battery}")
            self.led.color = QColor(*status.led)
            self.led.update()
        if isinstance(screen, remote.Screen):
            self.screen_line.setText("Screen: " + "  |  ".join(line.strip() for line in screen.lines if line.strip()))
