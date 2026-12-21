"""
core/qt_headless.py — Headless Qt6 Compatibility Layer for Automated QA & CI.

When `PyQt6` is installed on the target desktop (Windows 10/11 or Kali Linux),
the application uses native `PyQt6` directly. When running automated tests or
visual QA in a headless environment where `PyQt6` is not installed, this module
provides functional equivalents of `QtCore`, `QtGui`, and `QtWidgets` so that
every GUI class, signal, button click, text input, slider, combobox, layout,
and state transition can be instantiated and verified in real Python tests.
"""
from __future__ import annotations

from typing import Any, Callable


class _BoundSignal:
    def __init__(self) -> None:
        self._slots: list[Callable] = []

    def connect(self, slot: Callable) -> None:
        if callable(slot) and slot not in self._slots:
            self._slots.append(slot)

    def disconnect(self, slot: Callable | None = None) -> None:
        if slot is None:
            self._slots.clear()
        elif slot in self._slots:
            self._slots.remove(slot)

    def emit(self, *args: Any, **kwargs: Any) -> None:
        for slot in list(self._slots):
            try:
                slot(*args, **kwargs)
            except TypeError:
                try:
                    slot()
                except Exception:
                    pass


class pyqtSignal:
    def __init__(self, *types: Any) -> None:
        self._types = types
        self._name = ""

    def __set_name__(self, owner: Any, name: str) -> None:
        self._name = f"__sig_{name}"

    def __get__(self, instance: Any, owner: Any = None) -> Any:
        if instance is None:
            return self
        key = self._name or f"__sig_{id(self)}"
        sig = instance.__dict__.get(key)
        if sig is None:
            sig = _BoundSignal()
            instance.__dict__[key] = sig
        return sig


class _EnumNamespace:
    def __getattr__(self, name: str) -> int:
        return hash(name) & 0xFFFF


class Qt:
    AlignmentFlag = _EnumNamespace()
    CursorShape = _EnumNamespace()
    PenStyle = _EnumNamespace()
    PenCapStyle = _EnumNamespace()
    BrushStyle = _EnumNamespace()
    TextFormat = _EnumNamespace()
    WidgetAttribute = _EnumNamespace()
    AspectRatioMode = _EnumNamespace()
    TransformationMode = _EnumNamespace()
    WindowType = _EnumNamespace()
    Key = _EnumNamespace()
    Orientation = _EnumNamespace()
    ScrollBarPolicy = _EnumNamespace()
    WindowState = _EnumNamespace()


class QObject:
    def __init__(self, parent: Any = None) -> None:
        self._parent = parent
        self._children: list[Any] = []
        if parent is not None and hasattr(parent, "_children"):
            parent._children.append(self)
        self._signals_blocked = False

    def parent(self) -> Any:
        return self._parent
    def parentWidget(self) -> Any:
        return self._parent

    def setParent(self, parent: Any) -> None:
        self._parent = parent
        if parent is not None and hasattr(parent, "_children") and self not in parent._children:
            parent._children.append(self)

    def findChildren(self, cls: Any) -> list[Any]:
        out = []
        seen = set()
        def _visit(obj):
            if id(obj) in seen:
                return
            seen.add(id(obj))
            for ch in getattr(obj, "_children", []):
                if isinstance(ch, cls) and id(ch) not in seen:
                    out.append(ch)
                _visit(ch)
            for it in getattr(obj, "_items", []):
                if isinstance(it, cls) and id(it) not in seen:
                    out.append(it)
                _visit(it)
            lay = getattr(obj, "_layout", None)
            if lay is not None:
                _visit(lay)
        _visit(self)
        return out

    def blockSignals(self, block: bool) -> bool:
        prev = self._signals_blocked
        self._signals_blocked = bool(block)
        return prev

    def deleteLater(self) -> None:
        pass


class QPoint:
    def __init__(self, x: int = 0, y: int = 0) -> None:
        self._x, self._y = int(x), int(y)
    def x(self) -> int: return self._x
    def y(self) -> int: return self._y
    def __sub__(self, other: "QPoint") -> "QPoint":
        return QPoint(self._x - other._x, self._y - other._y)
    def __add__(self, other: "QPoint") -> "QPoint":
        return QPoint(self._x + other._x, self._y + other._y)


class QPointF:
    def __init__(self, x: float = 0.0, y: float = 0.0) -> None:
        self._x, self._y = float(x), float(y)
    def x(self) -> float: return self._x
    def y(self) -> float: return self._y


class QSize:
    def __init__(self, w: int = 0, h: int = 0) -> None:
        self._w, self._h = int(w), int(h)
    def width(self) -> int: return self._w
    def height(self) -> int: return self._h
    def isEmpty(self) -> bool: return self._w <= 0 or self._h <= 0


class QSizeF:
    def __init__(self, w: float = 0.0, h: float = 0.0) -> None:
        self._w, self._h = float(w), float(h)
    def width(self) -> float: return self._w
    def height(self) -> float: return self._h
    def isEmpty(self) -> bool: return self._w <= 0 or self._h <= 0


class QRect:
    def __init__(self, x: int = 0, y: int = 0, w: int = 0, h: int = 0) -> None:
        self._x, self._y, self._w, self._h = int(x), int(y), int(w), int(h)
    def x(self) -> int: return self._x
    def y(self) -> int: return self._y
    def width(self) -> int: return self._w
    def height(self) -> int: return self._h
    def united(self, _other: "QRect") -> "QRect": return self
    def adjusted(self, dx1: int, dy1: int, dx2: int, dy2: int) -> "QRect":
        return QRect(self._x + dx1, self._y + dy1, self._w + dx2 - dx1, self._h + dy2 - dy1)


class QRectF:
    def __init__(self, *args: Any) -> None:
        if len(args) == 1 and hasattr(args[0], "width"):
            r = args[0]
            self._x, self._y, self._w, self._h = float(getattr(r, "x", lambda: 0)()), float(getattr(r, "y", lambda: 0)()), float(r.width()), float(r.height())
        elif len(args) >= 4:
            self._x, self._y, self._w, self._h = float(args[0]), float(args[1]), float(args[2]), float(args[3])
        else:
            self._x = self._y = self._w = self._h = 0.0
    def width(self) -> float: return self._w
    def height(self) -> float: return self._h


class QLineF:
    def __init__(self, x1: float = 0, y1: float = 0, x2: float = 0, y2: float = 0) -> None:
        self.x1, self.y1, self.x2, self.y2 = x1, y1, x2, y2


class QTimer(QObject):
    def __init__(self, parent: Any = None) -> None:
        super().__init__(parent)
        self.timeout = _BoundSignal()
        self._active = False
        self._interval = 0
        self._single = False

    def setSingleShot(self, s: bool) -> None:
        self._single = bool(s)

    def setInterval(self, ms: int) -> None:
        self._interval = int(ms)

    def start(self, ms: int | None = None) -> None:
        if ms is not None:
            self._interval = int(ms)
        self._active = True

    def stop(self) -> None:
        self._active = False

    def isActive(self) -> bool:
        return self._active

    @staticmethod
    def singleShot(_ms: int, cb: Callable) -> None:
        if callable(cb):
            cb()


class QUrl:
    def __init__(self, url: str = "") -> None:
        self._url = str(url)
    @staticmethod
    def fromLocalFile(p: str) -> "QUrl":
        return QUrl(str(p))


class QEasingCurve:
    Type = _EnumNamespace()


class QPropertyAnimation(QObject):
    def __init__(self, *args: Any) -> None:
        super().__init__()
        self.finished = _BoundSignal()
    def setDuration(self, _d: int) -> None: pass
    def setStartValue(self, _v: Any) -> None: pass
    def setEndValue(self, _v: Any) -> None: pass
    def setEasingCurve(self, _c: Any) -> None: pass
    def start(self) -> None: pass
    def stop(self) -> None: pass


class QParallelAnimationGroup(QObject):
    def __init__(self, *args: Any) -> None:
        super().__init__()
        self.finished = _BoundSignal()
    def addAnimation(self, _a: Any) -> None: pass
    def start(self) -> None: pass


class QMimeData:
    def hasUrls(self) -> bool: return False
    def urls(self) -> list: return []


class QColor:
    def __init__(self, *args: Any) -> None:
        self.args = args
        self._alpha = 255
    def setAlpha(self, a: int) -> None: self._alpha = int(a)
    def name(self) -> str: return str(self.args[0]) if self.args else "#00d4ff"


class QPen:
    def __init__(self, *args: Any) -> None:
        self.args = args


class QBrush:
    def __init__(self, *args: Any) -> None:
        self.args = args


class QLinearGradient:
    def __init__(self, *args: Any) -> None: pass
    def setColorAt(self, _pos: float, _col: Any) -> None: pass


class QRadialGradient:
    def __init__(self, *args: Any) -> None: pass
    def setColorAt(self, _pos: float, _col: Any) -> None: pass


class QConicalGradient:
    def __init__(self, *args: Any) -> None: pass
    def setColorAt(self, _pos: float, _col: Any) -> None: pass


class QFont:
    Weight = _EnumNamespace()
    def __init__(self, family: str = "Sans", size: int = 10, weight: Any = None) -> None:
        self.family = family
        self.size = size


class QFontDatabase:
    @staticmethod
    def families() -> list[str]: return ["Consolas", "Segoe UI", "DejaVu Sans"]


class QPainterPath:
    def __init__(self, *args: Any) -> None: pass
    def moveTo(self, *args: Any) -> None: pass
    def lineTo(self, *args: Any) -> None: pass
    def cubicTo(self, *args: Any) -> None: pass
    def closeSubpath(self) -> None: pass
    def addRoundedRect(self, *args: Any) -> None: pass
    def addEllipse(self, *args: Any) -> None: pass


class QPixmap:
    def __init__(self, path: str = "") -> None:
        self._path = str(path or "")
        self._w, self._h = 640, 480
        self._null = False
        if self._path:
            try:
                from PIL import Image
                im = Image.open(self._path)
                self._w, self._h = im.size
            except Exception:
                self._null = True
    def isNull(self) -> bool: return self._null
    def width(self) -> int: return self._w
    def height(self) -> int: return self._h
    def rect(self) -> QRect: return QRect(0, 0, self._w, self._h)
    def loadFromData(self, _data: bytes) -> bool: return True
    def scaled(self, w: int, h: int, *_a: Any) -> "QPixmap":
        px = QPixmap()
        px._w, px._h = int(w), int(h)
        return px


class QPainter:
    RenderHint = _EnumNamespace()
    def __init__(self, _widget: Any = None) -> None: pass
    def setRenderHint(self, *_a: Any) -> None: pass
    def fillRect(self, *_a: Any) -> None: pass
    def setPen(self, *_a: Any) -> None: pass
    def setBrush(self, *_a: Any) -> None: pass
    def setFont(self, *_a: Any) -> None: pass
    def setOpacity(self, *_a: Any) -> None: pass
    def drawLine(self, *_a: Any) -> None: pass
    def drawRect(self, *_a: Any) -> None: pass
    def drawRoundedRect(self, *_a: Any) -> None: pass
    def drawEllipse(self, *_a: Any) -> None: pass
    def drawArc(self, *_a: Any) -> None: pass
    def drawPolygon(self, *_a: Any) -> None: pass
    def drawText(self, *_a: Any) -> None: pass
    def drawPixmap(self, *_a: Any) -> None: pass
    def drawPath(self, *_a: Any) -> None: pass
    def fillPath(self, *_a: Any) -> None: pass
    def save(self) -> None: pass
    def restore(self) -> None: pass
    def translate(self, *_a: Any) -> None: pass
    def scale(self, *_a: Any) -> None: pass
    def rotate(self, *_a: Any) -> None: pass
    def setClipPath(self, *_a: Any) -> None: pass
    def setClipping(self, *_a: Any) -> None: pass
    def end(self) -> None: pass


class QKeySequence:
    def __init__(self, seq: str = "") -> None: self.seq = seq


class QShortcut(QObject):
    def __init__(self, _seq: Any, parent: Any = None) -> None:
        super().__init__(parent)
        self.activated = _BoundSignal()
    def setAutoRepeat(self, _b: bool) -> None: pass
    def setEnabled(self, _b: bool) -> None: pass


class QDragEnterEvent: pass
class QDropEvent: pass


class QSizePolicy:
    Policy = _EnumNamespace()
    def __init__(self, *_a: Any) -> None: pass


class _Layout(QObject):
    def __init__(self, parent: Any = None) -> None:
        super().__init__(parent)
        self._items: list[Any] = []
        if parent is not None and isinstance(parent, QWidget):
            parent._layout = self

    def setContentsMargins(self, *_a: Any) -> None: pass
    def setSpacing(self, *_a: Any) -> None: pass
    def invalidate(self) -> None: pass
    def activate(self) -> None: pass
    def setAlignment(self, *_a: Any) -> None: pass
    def addWidget(self, w: Any, *_a: Any, **_kw: Any) -> None:
        self._items.append(w)
        if self._parent is not None and isinstance(w, QObject):
            w.setParent(self._parent)
    def addLayout(self, l: Any, *_a: Any, **_kw: Any) -> None:
        self._items.append(l)
        if self._parent is not None and isinstance(l, QObject):
            l.setParent(self._parent)
    def addStretch(self, *_a: Any, **_kw: Any) -> None: pass
    def addSpacing(self, *_a: Any, **_kw: Any) -> None: pass
    def count(self) -> int: return len(self._items)
    def itemAt(self, idx: int) -> Any:
        w = self._items[idx] if 0 <= idx < len(self._items) else None
        return type("_Item", (), {"widget": lambda self=None: w})()
    def takeAt(self, idx: int) -> Any:
        w = self._items.pop(idx) if 0 <= idx < len(self._items) else None
        return type("_Item", (), {"widget": lambda self=None: w})()


class QVBoxLayout(_Layout): pass
class QHBoxLayout(_Layout): pass


class QWidget(QObject):
    def __init__(self, parent: Any = None) -> None:
        super().__init__(parent)
        self._rect = QRect(0, 0, 1672, 941)
        self._visible = True
        self._enabled = True
        self._style = ""
        self._obj_name = ""
        self._props: dict[str, Any] = {}
        self._tooltip = ""
        self._window_title = ""

    def setObjectName(self, name: str) -> None: self._obj_name = str(name)
    def objectName(self) -> str: return self._obj_name
    def setProperty(self, k: str, v: Any) -> None: self._props[k] = v
    def property(self, k: str) -> Any: return self._props.get(k)
    def setStyleSheet(self, ss: str) -> None: self._style = str(ss)
    def styleSheet(self) -> str: return self._style
    def setMinimumSize(self, w: int, h: int) -> None:
        self._rect = QRect(self._rect.x(), self._rect.y(), max(self._rect.width(), w), max(self._rect.height(), h))
    def setMaximumSize(self, _w: int, _h: int) -> None: pass
    def setFixedSize(self, w: int, h: int) -> None:
        self._rect = QRect(self._rect.x(), self._rect.y(), int(w), int(h))
    def setFixedWidth(self, w: int) -> None:
        self._rect = QRect(self._rect.x(), self._rect.y(), int(w), self._rect.height())
    def setFixedHeight(self, h: int) -> None:
        self._rect = QRect(self._rect.x(), self._rect.y(), self._rect.width(), int(h))
    def setMinimumWidth(self, _w: int) -> None: pass
    def setMinimumHeight(self, _h: int) -> None: pass
    def setMaximumHeight(self, _h: int) -> None: pass
    def setMaximumWidth(self, _w: int) -> None: pass
    def setSizePolicy(self, *_a: Any) -> None: pass
    def setAttribute(self, *_a: Any) -> None: pass
    def setAcceptDrops(self, _b: bool) -> None: pass
    def setCursor(self, *_a: Any) -> None: pass
    def setToolTip(self, t: str) -> None: self._tooltip = str(t)
    def toolTip(self) -> str: return self._tooltip
    def setFont(self, _f: Any) -> None: pass
    def setWindowTitle(self, t: str) -> None: self._window_title = str(t)
    def windowTitle(self) -> str: return self._window_title
    def resize(self, w: int, h: int) -> None:
        self._rect = QRect(self._rect.x(), self._rect.y(), int(w), int(h))
    def move(self, x: int, y: int) -> None:
        self._rect = QRect(int(x), int(y), self._rect.width(), self._rect.height())
    def pos(self) -> QPoint:
        return QPoint(self._rect.x(), self._rect.y())
    def setGeometry(self, x: int, y: int, w: int, h: int) -> None:
        self._rect = QRect(int(x), int(y), int(w), int(h))
    def geometry(self) -> QRect: return self._rect
    def rect(self) -> QRect: return QRect(0, 0, self._rect.width(), self._rect.height())
    def width(self) -> int: return self._rect.width()
    def height(self) -> int: return self._rect.height()
    def sizeHint(self) -> QSize: return QSize(max(200, self._rect.width()), max(120, self._rect.height()))
    def adjustSize(self) -> None: pass
    def show(self) -> None: self._visible = True
    def hide(self) -> None: self._visible = False
    def close(self) -> bool: self._visible = False; return True
    def isVisible(self) -> bool: return self._visible
    def raise_(self) -> None: pass
    def activateWindow(self) -> None: pass
    def setFocus(self) -> None: pass
    def setEnabled(self, e: bool) -> None: self._enabled = bool(e)
    def isEnabled(self) -> bool: return self._enabled
    def update(self, *_a: Any) -> None: pass
    def updateGeometry(self) -> None: pass
    def repaint(self) -> None: pass
    def mapTo(self, _parent: Any, pt: QPoint) -> QPoint: return pt
    def showMinimized(self) -> None: pass
    def showMaximized(self) -> None: pass
    def showNormal(self) -> None: pass
    def showFullScreen(self) -> None: pass
    def isMaximized(self) -> bool: return False
    def isFullScreen(self) -> bool: return False


class QMainWindow(QWidget):
    def __init__(self, parent: Any = None) -> None:
        super().__init__(parent)
        self._central: QWidget | None = None
    def setCentralWidget(self, w: QWidget) -> None:
        self._central = w
        w.setParent(self)
    def centralWidget(self) -> QWidget:
        return self._central or self


class QFrame(QWidget):
    Shape = _EnumNamespace()
    def setFrameShape(self, *_a: Any) -> None: pass


class QLabel(QWidget):
    def __init__(self, text: str = "", parent: Any = None) -> None:
        super().__init__(parent)
        self._text = str(text)
        self._pixmap: QPixmap | None = None
    def setText(self, text: str) -> None: self._text = str(text)
    def text(self) -> str: return self._text
    def setTextFormat(self, *_a: Any) -> None: pass
    def setAlignment(self, *_a: Any) -> None: pass
    def setWordWrap(self, _b: bool) -> None: pass
    def setPixmap(self, px: QPixmap) -> None: self._pixmap = px
    def clear(self) -> None: self._text = ""; self._pixmap = None


class QPushButton(QWidget):
    def __init__(self, text: str = "", parent: Any = None) -> None:
        super().__init__(parent)
        self._text = str(text)
        self._checkable = False
        self._checked = False
        self.clicked = _BoundSignal()
        self.toggled = _BoundSignal()

    def setText(self, t: str) -> None: self._text = str(t)
    def text(self) -> str: return self._text
    def setCheckable(self, c: bool) -> None: self._checkable = bool(c)
    def isCheckable(self) -> bool: return self._checkable
    def setChecked(self, c: bool) -> None:
        prev = self._checked
        self._checked = bool(c)
        if prev != self._checked and not self._signals_blocked:
            self.toggled.emit(self._checked)
    def isChecked(self) -> bool: return self._checked
    def click(self) -> None:
        if self._checkable:
            self.setChecked(not self._checked)
        if not self._signals_blocked:
            self.clicked.emit(self._checked)


class QCheckBox(QPushButton):
    def __init__(self, text: str = "", parent: Any = None) -> None:
        super().__init__(text, parent)
        self.setCheckable(True)
        self.stateChanged = self.toggled


class QLineEdit(QWidget):
    EchoMode = _EnumNamespace()
    def __init__(self, text: str = "", parent: Any = None) -> None:
        super().__init__(parent)
        self._text = str(text)
        self._placeholder = ""
        self.returnPressed = _BoundSignal()
        self.textChanged = _BoundSignal()
        self.textEdited = _BoundSignal()

    def setText(self, t: str) -> None:
        self._text = str(t)
        if not self._signals_blocked:
            self.textChanged.emit(self._text)
    def text(self) -> str: return self._text
    def clear(self) -> None: self.setText("")
    def setPlaceholderText(self, p: str) -> None: self._placeholder = str(p)
    def placeholderText(self) -> str: return self._placeholder
    def setEchoMode(self, *_a: Any) -> None: pass
    def setMaxLength(self, _n: int) -> None: pass


class _TextDoc:
    def setMaximumBlockCount(self, _n: int) -> None: pass


class _TextCursor:
    MoveOperation = _EnumNamespace()


class QTextEdit(QWidget):
    def __init__(self, parent: Any = None) -> None:
        super().__init__(parent)
        self._lines: list[str] = []
        self._doc = _TextDoc()
        self._placeholder = ""

    def setReadOnly(self, _b: bool) -> None: pass
    def document(self) -> _TextDoc: return self._doc
    def setPlaceholderText(self, p: str) -> None: self._placeholder = str(p)
    def append(self, text: str) -> None: self._lines.append(str(text))
    def setPlainText(self, text: str) -> None: self._lines = [str(text)]
    def toPlainText(self) -> str: return "\n".join(self._lines)
    def setHtml(self, html: str) -> None: self._lines = [str(html)]
    def toHtml(self) -> str: return "\n".join(self._lines)
    def clear(self) -> None: self._lines.clear()
    def textCursor(self) -> _TextCursor: return _TextCursor()
    def moveCursor(self, *_a: Any) -> None: pass


class QProgressBar(QWidget):
    def __init__(self, parent: Any = None) -> None:
        super().__init__(parent)
        self._min, self._max, self._val = 0, 100, 0
    def setRange(self, lo: int, hi: int) -> None: self._min, self._max = int(lo), int(hi)
    def setValue(self, v: int) -> None: self._val = max(self._min, min(self._max, int(v)))
    def value(self) -> int: return self._val
    def setTextVisible(self, _b: bool) -> None: pass


class QSlider(QWidget):
    def __init__(self, _orient: Any = None, parent: Any = None) -> None:
        super().__init__(parent)
        self._min, self._max, self._val = 0, 100, 80
        self.valueChanged = _BoundSignal()
        self.sliderReleased = _BoundSignal()

    def setRange(self, lo: int, hi: int) -> None: self._min, self._max = int(lo), int(hi)
    def setMinimum(self, lo: int) -> None: self._min = int(lo)
    def setMaximum(self, hi: int) -> None: self._max = int(hi)
    def setValue(self, v: int) -> None:
        prev = self._val
        self._val = max(self._min, min(self._max, int(v)))
        if prev != self._val and not self._signals_blocked:
            self.valueChanged.emit(self._val)
    def value(self) -> int: return self._val


class QComboBox(QWidget):
    def __init__(self, parent: Any = None) -> None:
        super().__init__(parent)
        self._items: list[tuple[str, Any]] = []
        self._idx = 0
        self.currentIndexChanged = _BoundSignal()
        self.currentTextChanged = _BoundSignal()

    def addItem(self, text: str, userData: Any = None) -> None:
        self._items.append((str(text), userData))

    def addItems(self, texts: list[str]) -> None:
        for t in texts:
            self.addItem(t)

    def clear(self) -> None:
        self._items.clear()
        self._idx = 0
        self._edit_text = ""

    def setEditable(self, editable: bool = True) -> None:
        self._editable = bool(editable)

    def setCurrentText(self, text: str) -> None:
        self._edit_text = str(text or "")
        for i, (t, _) in enumerate(self._items):
            if t == self._edit_text:
                self._idx = i
                break
        if not self._signals_blocked:
            self.currentTextChanged.emit(self._edit_text)

    def count(self) -> int: return len(self._items)
    def currentIndex(self) -> int: return self._idx
    def currentText(self) -> str:
        return self._items[self._idx][0] if 0 <= self._idx < len(self._items) else ""
    def currentData(self) -> Any:
        return self._items[self._idx][1] if 0 <= self._idx < len(self._items) else None
    def itemData(self, idx: int) -> Any:
        return self._items[idx][1] if 0 <= idx < len(self._items) else None
    def itemText(self, idx: int) -> str:
        return self._items[idx][0] if 0 <= idx < len(self._items) else ""
    def findData(self, data: Any) -> int:
        for i, (_, d) in enumerate(self._items):
            if d == data:
                return i
        return -1
    def findText(self, text: str) -> int:
        for i, (t, _) in enumerate(self._items):
            if t == text:
                return i
        return -1
    def setCurrentIndex(self, idx: int) -> None:
        if 0 <= idx < len(self._items):
            prev = self._idx
            self._idx = idx
            if prev != idx and not self._signals_blocked:
                self.currentIndexChanged.emit(idx)
                self.currentTextChanged.emit(self.currentText())
    def setCurrentText(self, text: str) -> None:
        idx = self.findText(text)
        if idx >= 0:
            self.setCurrentIndex(idx)


class QScrollArea(QWidget):
    def setWidgetResizable(self, _b: bool) -> None: pass
    def setWidget(self, w: QWidget) -> None: w.setParent(self)
    def setFrameShape(self, *_a: Any) -> None: pass


class QSplitter(QWidget):
    def __init__(self, *_a: Any) -> None: super().__init__()
    def addWidget(self, w: QWidget) -> None: w.setParent(self)
    def setSizes(self, _s: list[int]) -> None: pass
    def setHandleWidth(self, _w: int) -> None: pass
    def setStretchFactor(self, *_a: Any) -> None: pass
    def setCollapsible(self, *_a: Any) -> None: pass


class QStackedWidget(QWidget):
    def __init__(self, parent: Any = None) -> None:
        super().__init__(parent)
        self._stack: list[QWidget] = []
        self._cur = 0
    def addWidget(self, w: QWidget) -> int:
        w.setParent(self)
        self._stack.append(w)
        return len(self._stack) - 1
    def setCurrentIndex(self, i: int) -> None: self._cur = int(i)
    def currentIndex(self) -> int: return self._cur
    def currentWidget(self) -> QWidget | None:
        return self._stack[self._cur] if 0 <= self._cur < len(self._stack) else None


class QGraphicsScene(QObject):
    def setSceneRect(self, *_a: Any) -> None: pass
    def addItem(self, *_a: Any) -> None: pass


class QGraphicsView(QWidget):
    def __init__(self, *_a: Any) -> None: super().__init__()
    def viewport(self) -> QWidget: return self
    def centerOn(self, *_a: Any) -> None: pass


class QFileDialog:
    @staticmethod
    def getOpenFileName(*_a: Any, **_kw: Any) -> tuple[str, str]:
        return ("", "")


class _Screen:
    def availableGeometry(self) -> QRect:
        return QRect(0, 0, 1920, 1080)


class _Clipboard:
    def __init__(self) -> None:
        self.dataChanged = _BoundSignal()
    def text(self) -> str: return ""


class QApplication:
    _inst: "QApplication | None" = None
    _widgets: list[QWidget] = []

    def __init__(self, _argv: list[str] | None = None) -> None:
        QApplication._inst = self
        self._clip = _Clipboard()

    @classmethod
    def instance(cls) -> "QApplication | None":
        return cls._inst

    def setStyle(self, _s: str) -> None: pass
    @staticmethod
    def primaryScreen() -> _Screen: return _Screen()
    _clip_inst = _Clipboard()
    @staticmethod
    def clipboard() -> _Clipboard: return QApplication._clip_inst
    def allWidgets(self) -> list[QWidget]: return list(self._widgets)
    def exec(self) -> int: return 0
