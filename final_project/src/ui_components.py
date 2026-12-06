"""Reusable Qt components for the real ELAN desktop application.

Decorative vector rendering never changes biometric pixels. Animation runs only
for visible state changes and never represents hardware completion percentages.
"""
import math
import numpy as np
from PySide6.QtCore import Qt, QSize, QRectF, QPointF, Property, QPropertyAnimation, QEasingCurve, QEvent
from PySide6.QtGui import QColor, QPainter, QPen, QPainterPath, QLinearGradient, QRadialGradient, QImage
from PySide6.QtWidgets import QWidget, QFrame, QPushButton, QLabel, QVBoxLayout, QGridLayout, QSizePolicy, QApplication
from PySide6.QtSvg import QSvgRenderer
from .design import COLORS, SPACE, TYPE, TIMING, PREFERENCES, register_motion, svg_bytes

PROJECT_TITLE = 'Fingerprint Attendance Device with Image Quality Analysis'

def _blend(first, second, amount):
    a, b = QColor(first), QColor(second)
    amount = max(0.0, min(1.0, amount))
    return QColor(round(a.red()+(b.red()-a.red())*amount),
                  round(a.green()+(b.green()-a.green())*amount),
                  round(a.blue()+(b.blue()-a.blue())*amount))

def _animation(owner, name, duration):
    result = QPropertyAnimation(owner, name, owner)
    result.setDuration(duration)
    result.setEasingCurve(QEasingCurve.OutCubic)
    return result

class Card(QFrame):
    def __init__(self, parent=None, elevated=False):
        super().__init__(parent)
        self.setObjectName('Card')
        if elevated:
            self.setStyleSheet(f'QFrame#Card {{background:{COLORS["elevated"]};border:1px solid {COLORS["border"]};border-radius:14px;}}')
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

class SectionTitle(QLabel):
    def __init__(self, text='', parent=None):
        super().__init__(text, parent)
        self.setObjectName('SectionTitle')
        self.setWordWrap(True)

class Button(QPushButton):
    """Paint-only hover/press animation; neighboring layout geometry never moves."""
    def __init__(self, text='', kind='primary', parent=None):
        super().__init__(text, parent)
        self.kind = kind
        self._hover = 0.0
        self._press = 0.0
        self._active = 0.0
        self._reduced = PREFERENCES['reduced_motion']
        self._hover_animation = _animation(self, b'hoverAmount', TIMING['fast'])
        self._press_animation = _animation(self, b'pressAmount', TIMING['instant'])
        self._active_animation = _animation(self, b'activeAmount', TIMING['normal'])
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMinimumHeight(40)
        self.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
        self.setAccessibleName(text)
        self.pressed.connect(lambda: self._animate_press(1.0))
        self.released.connect(lambda: self._animate_press(0.0))
        self.toggled.connect(lambda value: self._animate(self._active_animation, float(value), self.set_active))
        register_motion(self)

    def sizeHint(self):
        if self.property('nav') and not self.text():
            return QSize(40, 42)
        extra = self.iconSize().width()+9 if not self.icon().isNull() else 0
        return QSize(max(90, self.fontMetrics().horizontalAdvance(self.text())+34+extra), 42)

    def minimumSizeHint(self):
        return QSize(40, 40) if self.property('nav') else super().minimumSizeHint()

    def setText(self, text):
        super().setText(text)
        if text or not self.accessibleName():
            self.setAccessibleName(text)
        self.updateGeometry()

    def get_hover(self): return self._hover
    def set_hover(self, value): self._hover = value; self.update()
    hoverAmount = Property(float, get_hover, set_hover)
    def get_press(self): return self._press
    def set_press(self, value): self._press = value; self.update()
    pressAmount = Property(float, get_press, set_press)
    def get_active(self): return self._active
    def set_active(self, value): self._active = value; self.update()
    activeAmount = Property(float, get_active, set_active)

    def _animate(self, animation, value, setter):
        animation.stop()
        if self._reduced or not self.isVisible():
            setter(value)
        else:
            animation.setStartValue(animation.targetObject().property(bytes(animation.propertyName()).decode()))
            animation.setEndValue(value)
            animation.start()

    def _animate_press(self, value):
        self._animate(self._press_animation, value, self.set_press)

    def enterEvent(self, event):
        self._animate(self._hover_animation, 1.0, self.set_hover)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._animate(self._hover_animation, 0.0, self.set_hover)
        super().leaveEvent(event)

    def hideEvent(self, event):
        self._hover_animation.stop(); self._press_animation.stop(); self._active_animation.stop()
        self._hover = self._press = 0.0
        self._active = float(self.isChecked())
        super().hideEvent(event)

    def set_reduced_motion(self, enabled):
        self._reduced = bool(enabled)
        self._hover_animation.stop(); self._press_animation.stop(); self._active_animation.stop()
        self._hover = 1.0 if self.underMouse() else 0.0
        self._press = 0.0
        self._active = float(self.isChecked())
        self.update()

    set_reduce_motion = set_reduced_motion

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setFont(self.font())
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        navigation = bool(self.property('nav'))
        if not self.isEnabled():
            background, foreground, border = COLORS['surface'], COLORS['muted'], COLORS['border']
        elif navigation:
            base = COLORS['surface'] if PREFERENCES['reduced_transparency'] else '#201E32'
            hovered = _blend(base, COLORS['glass'], self._hover)
            background = _blend(hovered, '#393152', self._active)
            foreground = COLORS['text'] if self.isChecked() else COLORS['secondary']
            border = background
        elif self.kind == 'primary':
            background = _blend(COLORS['primary'], COLORS['primary_hover'], self._hover)
            foreground, border = COLORS['ink'], COLORS['primary']
        elif self.kind == 'danger':
            background = _blend('#352330', '#4B2B3B', self._hover)
            foreground, border = COLORS['error'], '#A45E70'
        elif self.kind == 'ghost':
            background = _blend(COLORS['surface'], COLORS['glass'], self._hover)
            foreground, border = COLORS['text'], COLORS['border']
        else:
            background = _blend(COLORS['elevated'], '#34364C', self._hover)
            foreground, border = COLORS['text'], COLORS['control_border']
        painter.setPen(QPen(QColor(border), 1))
        painter.setBrush(QColor(background))
        painter.drawRoundedRect(rect.adjusted(self._press, self._press, -self._press, -self._press), 8, 8)
        if navigation and self._active > 0.01:
            painter.setOpacity(self._active)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(COLORS['primary']))
            painter.drawRoundedRect(QRectF(rect.left()+1, rect.top()+8, 3, rect.height()-16), 1.5, 1.5)
            painter.setOpacity(1)
        if self.hasFocus():
            painter.setBrush(Qt.NoBrush)
            focus_color = COLORS['ink'] if self.kind == 'primary' else COLORS['cyan']
            painter.setPen(QPen(QColor(focus_color), 2))
            painter.drawRoundedRect(rect.adjusted(3, 3, -3, -3), 6, 6)
        painter.setPen(QColor(foreground))
        content = rect.adjusted(12, self._press, -12, self._press)
        if navigation:
            if not self.icon().isNull():
                icon_size = self.iconSize()
                left = rect.left()+12 if self.text() else (self.width()-icon_size.width())/2
                target = QRectF(left, (self.height()-icon_size.height())/2+self._press,
                                icon_size.width(), icon_size.height())
                self.icon().paint(painter, target.toRect())
                content.setLeft(target.right()+10)
            if self.text():
                text = self.fontMetrics().elidedText(self.text(), Qt.ElideRight, max(1, int(content.width())))
                painter.drawText(content, Qt.AlignVCenter | Qt.AlignLeft, text)
            return
        if not self.icon().isNull():
            icon_size = self.iconSize()
            total = icon_size.width()+9+self.fontMetrics().horizontalAdvance(self.text())
            left = (self.width()-total)/2
            target = QRectF(left, (self.height()-icon_size.height())/2+self._press,
                            icon_size.width(), icon_size.height())
            self.icon().paint(painter, target.toRect())
            content.setLeft(left+icon_size.width()+9)
            painter.drawText(content, Qt.AlignVCenter | Qt.AlignLeft, self.text())
        else:
            painter.drawText(content, Qt.AlignCenter, self.text())

class Hero(Card):
    """Static, procedural ambient identity. Never a screenshot or biometric sample."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(150)
        self.setMaximumHeight(190)
        self._fingerprint = QSvgRenderer(svg_bytes('fingerprint', COLORS['cyan']), self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        eyebrow = QLabel('FINGERPRINT LAB  /  GROUP 14')
        eyebrow.setObjectName('Eyebrow')
        layout.addWidget(eyebrow)
        self.title_label = QLabel('Fingerprint Attendance Device\nwith Image Quality Analysis')
        self.title_label.setObjectName('HeroTitle')
        font = self.title_label.font(); font.setPixelSize(22); font.setWeight(font.Weight.DemiBold)
        self.title_label.setFont(font)
        self.title_label.setWordWrap(True)
        layout.addWidget(self.title_label)
        layout.addStretch()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect()).adjusted(.5, .5, -.5, -.5)
        gradient = QLinearGradient(rect.topLeft(), rect.bottomRight())
        gradient.setColorAt(0, QColor('#29233E'))
        gradient.setColorAt(.65, QColor('#20283C'))
        gradient.setColorAt(1, QColor('#19333F'))
        painter.setPen(QPen(QColor(COLORS['highlight']), 1))
        painter.setBrush(QColor(COLORS['surface']) if PREFERENCES['reduced_transparency'] else gradient)
        painter.drawRoundedRect(rect, 16, 16)
        if self.width() >= 670:
            painter.setOpacity(.16)
            target = QRectF(self.width()-172, 18, 138, 138)
            self._fingerprint.render(painter, target)
            painter.setOpacity(1)

class _ScannerGraphic(QWidget):
    def __init__(self, owner):
        super().__init__(owner)
        self.owner = owner
        self.renderer = QSvgRenderer(svg_bytes('fingerprint', COLORS['cyan']), self)
        self.setMinimumHeight(194)
        self.setMaximumHeight(230)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

    def paintEvent(self, event):
        owner = self.owner
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        size = min(180.0, self.width()-28.0, self.height()-18.0)
        rect = QRectF((self.width()-size)/2, (self.height()-size)/2, size, size)
        color = owner.state_color()
        painter.setPen(QPen(QColor(COLORS['border']), 1))
        painter.setBrush(QColor('#171B2A'))
        painter.drawRoundedRect(rect, 18, 18)
        # Decorative vector stays visually separate from every measured image.
        painter.setOpacity(.58 if owner.phase in ('IDLE', 'UNAVAILABLE', 'CANCELLED') else .85)
        self.renderer.render(painter, rect.adjusted(size*.205, size*.145, -size*.205, -size*.145))
        painter.setOpacity(1)
        painter.setPen(QPen(QColor(color), 2))
        corner = 16
        for point, sx, sy in ((rect.topLeft(), 1, 1), (rect.topRight(), -1, 1),
                              (rect.bottomLeft(), 1, -1), (rect.bottomRight(), -1, -1)):
            path = QPainterPath(point+QPointF(0, sy*corner))
            path.lineTo(point)
            path.lineTo(point+QPointF(sx*corner, 0))
            painter.drawPath(path)
        if owner.phase in ('WAITING', 'CAPTURING'):
            y = rect.top()+14+(rect.height()-28)*owner._scan_phase
            gradient = QLinearGradient(rect.left()+10, y, rect.right()-10, y)
            gradient.setColorAt(0, QColor('#15505B'))
            gradient.setColorAt(.5, QColor(COLORS['cyan']))
            gradient.setColorAt(1, QColor('#15505B'))
            painter.setPen(QPen(gradient, 2))
            painter.drawLine(QPointF(rect.left()+10, y), QPointF(rect.right()-10, y))
        elif owner.phase in ('PROCESSING', 'MATCHING', 'ANALYZING'):
            painter.setPen(QPen(QColor(COLORS['primary']), 2.5))
            painter.drawArc(rect.adjusted(12, 12, -12, -12), int(owner._scan_phase*360*16), 80*16)
        elif owner.phase == 'SUCCESS':
            painter.fillRect(rect.adjusted(27, 27, -27, -27), QColor('#171B2A'))
            p0 = rect.center()+QPointF(-31, 0)
            p1 = rect.center()+QPointF(-8, 23)
            p2 = rect.center()+QPointF(34, -27)
            path = QPainterPath(p0)
            progress = owner._success
            if progress <= .35:
                path.lineTo(p0+(p1-p0)*(progress/.35))
            else:
                path.lineTo(p1)
                path.lineTo(p1+(p2-p1)*((progress-.35)/.65))
            pen = QPen(QColor(COLORS['success']), 4)
            pen.setCapStyle(Qt.RoundCap); pen.setJoinStyle(Qt.RoundJoin)
            painter.setPen(pen)
            painter.drawPath(path)

class Scanner(QWidget):
    STATES = {
        'IDLE': 'Sẵn sàng quét', 'WAITING': 'Đang chờ ngón tay',
        'CAPTURING': 'Đang thu ảnh', 'PROCESSING': 'Đang xử lý ảnh',
        'MATCHING': 'Đang đối chiếu', 'ANALYZING': 'Đang phân tích',
        'SUCCESS': 'Hoàn tất', 'FAILED': 'Không thành công',
        'RETRY': 'Thu lại mẫu', 'UNAVAILABLE': 'Cảm biến chưa sẵn sàng',
        'CANCELLED': 'Đã hủy',
    }
    BUSY = frozenset(('WAITING', 'CAPTURING', 'PROCESSING', 'MATCHING', 'ANALYZING'))

    def __init__(self, parent=None):
        super().__init__(parent)
        self.phase = 'IDLE'
        self._scan_phase = .5
        self._success = 1.0
        self._reduced = PREFERENCES['reduced_motion']
        self._scan_animation = QPropertyAnimation(self, b'scanPhase', self)
        self._scan_animation.setLoopCount(-1)
        self._scan_animation.setEasingCurve(QEasingCurve.Linear)
        self._success_animation = _animation(self, b'successProgress', TIMING['slow'])
        self.graphic = _ScannerGraphic(self)
        self.title = QLabel(self.STATES['IDLE'])
        self.title.setObjectName('ScannerTitle')
        self.title.setAlignment(Qt.AlignCenter)
        self.title.setWordWrap(True)
        font = self.title.font(); font.setPixelSize(17); font.setWeight(font.Weight.DemiBold)
        self.title.setFont(font)
        self.detail = QLabel('')
        self.detail.setAlignment(Qt.AlignCenter); self.detail.setWordWrap(True)
        self.detail.setObjectName('Secondary')
        self.detail.hide()
        self._text_column = QWidget(self)
        text_layout = QVBoxLayout(self._text_column)
        text_layout.setContentsMargins(0, 0, 0, 0); text_layout.setSpacing(6)
        text_layout.addStretch(1); text_layout.addWidget(self.title)
        text_layout.addWidget(self.detail); text_layout.addStretch(1)
        self._layout = QGridLayout(self)
        self._layout.setContentsMargins(8, 8, 8, 12); self._layout.setSpacing(12)
        self._compact = False
        self._horizontal = None
        self._reflow()
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setAccessibleName('Trạng thái thu vân tay')
        register_motion(self)

    def sizeHint(self):
        if self._compact:
            return QSize(460, 146)
        return QSize(650, 184) if self._horizontal else QSize(320, 254)

    def set_compact(self, enabled):
        self._compact = bool(enabled)
        self._horizontal = None
        self._reflow()
        self.updateGeometry()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, '_layout'):
            self._reflow()

    def _reflow(self):
        horizontal = self._compact or self.width() >= 650
        if self._horizontal == horizontal:
            return
        self._horizontal = horizontal
        while self._layout.count():
            self._layout.takeAt(0)
        if horizontal:
            if self._compact:
                self.graphic.setFixedSize(130, 130)
            else:
                self.graphic.setMinimumSize(164, 150); self.graphic.setMaximumSize(164, 164)
            self._layout.setColumnStretch(0, 0); self._layout.setColumnStretch(1, 1)
            self._layout.addWidget(self.graphic, 0, 0, 2, 1)
            self._layout.addWidget(self._text_column, 0, 1, 2, 1)
            for label in (self.title, self.detail):
                label.setMinimumWidth(0)
                label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
                label.setMaximumWidth(16777215)
            self.title.setAlignment(Qt.AlignLeft); self.detail.setAlignment(Qt.AlignLeft)
            if self._compact:
                self._layout.setContentsMargins(0, 4, 0, 12)
                self.setFixedHeight(146)
            else:
                self._layout.setContentsMargins(8, 8, 8, 12)
                self.setMinimumHeight(172); self.setMaximumHeight(210)
        else:
            self._layout.setContentsMargins(8, 8, 8, 12)
            self.graphic.setMinimumSize(120, 170); self.graphic.setMaximumSize(16777215, 194)
            self._layout.setColumnStretch(0, 1); self._layout.setColumnStretch(1, 0)
            self._layout.addWidget(self.graphic, 0, 0)
            self._layout.addWidget(self._text_column, 1, 0)
            self.title.setAlignment(Qt.AlignCenter); self.detail.setAlignment(Qt.AlignCenter)
            self.setMinimumHeight(226); self.setMaximumHeight(280)

    def get_scan_phase(self): return self._scan_phase
    def set_scan_phase(self, value): self._scan_phase = value; self.graphic.update()
    scanPhase = Property(float, get_scan_phase, set_scan_phase)
    def get_success(self): return self._success
    def set_success(self, value): self._success = value; self.graphic.update()
    successProgress = Property(float, get_success, set_success)

    def state_color(self):
        if self.phase == 'SUCCESS': return COLORS['success']
        if self.phase == 'FAILED': return COLORS['error']
        if self.phase in ('RETRY', 'UNAVAILABLE'): return COLORS['warning']
        if self.phase == 'CANCELLED': return COLORS['muted']
        return COLORS['cyan'] if self.phase in self.BUSY else COLORS['highlight']

    def set_state(self, state, text=''):
        state = str(state).upper()
        if state not in self.STATES:
            raise ValueError('Unknown scanner state: '+state)
        previous = self.phase
        self.stop()
        self.phase = state
        self.title.setText(self.STATES[state])
        self.detail.setText(str(text))
        self.detail.setVisible(bool(text))
        self.setAccessibleDescription(self.STATES[state]+(' — '+str(text) if text else ''))
        self._success = 0.0 if state == 'SUCCESS' and previous != 'SUCCESS' and not self._reduced else 1.0
        self._sync_motion()
        self.graphic.update()

    def _sync_motion(self):
        self._scan_animation.stop()
        if self._reduced or not self.isVisible() or self.window().isMinimized():
            self._scan_phase = .5
            self._success = 1.0
            self.graphic.update()
            return
        if self.phase in self.BUSY:
            self._scan_animation.setDuration(TIMING['scan'] if self.phase in ('WAITING', 'CAPTURING') else 1400)
            self._scan_animation.setStartValue(0.0)
            self._scan_animation.setEndValue(1.0)
            self._scan_animation.start()
        elif self.phase == 'SUCCESS' and self._success < 1.0:
            self._success_animation.setStartValue(0.0)
            self._success_animation.setEndValue(1.0)
            self._success_animation.start()

    def set_reduced_motion(self, enabled):
        self._reduced = bool(enabled)
        self._success_animation.stop()
        self._sync_motion()
    set_reduce_motion = set_reduced_motion

    def showEvent(self, event):
        super().showEvent(event)
        self.window().installEventFilter(self)
        self._sync_motion()

    def hideEvent(self, event):
        self.stop()
        super().hideEvent(event)

    def eventFilter(self, watched, event):
        if event.type() == QEvent.WindowStateChange:
            self._sync_motion()
        return super().eventFilter(watched, event)

    def stop(self):
        self._scan_animation.stop()
        self._success_animation.stop()
    dispose = stop

    def closeEvent(self, event):
        self.stop()
        super().closeEvent(event)

class ImagePreview(QWidget):
    """Opaque, aspect-preserving grayscale data view; decoration never tints pixels."""
    def __init__(self, title='', parent=None):
        if isinstance(title, QWidget):
            parent, title = title, ''
        super().__init__(parent)
        self.preview_title = str(title)
        self._array = None
        self._image = QImage()
        self.setMinimumSize(120, 150)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setAccessibleName(self.preview_title or 'Ảnh vân tay')

    @property
    def array(self):
        return self._array

    def set_array(self, array):
        if array is None:
            self._array = None
            self._image = QImage()
        else:
            values = np.asarray(array)
            if values.ndim != 2 or values.dtype != np.uint8 or min(values.shape) <= 0:
                raise ValueError('Preview requires a non-empty uint8 grayscale array')
            self._array = np.ascontiguousarray(values).copy()
            height, width = self._array.shape
            self._image = QImage(self._array.data, width, height, self._array.strides[0],
                                 QImage.Format_Grayscale8).copy()
        self.update()

    def clear(self): self.set_array(None)

    def sizeHint(self):
        return QSize(220, 245)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect()).adjusted(.5, .5, -.5, -.5)
        painter.setPen(QPen(QColor(COLORS['border']), 1))
        painter.setBrush(QColor('#10121C'))
        painter.drawRoundedRect(rect, 10, 10)
        painter.setPen(QColor(COLORS['secondary']))
        if self.preview_title:
            painter.drawText(QRectF(12, 10, self.width()-24, 22), Qt.AlignLeft | Qt.AlignVCenter, self.preview_title)
        area = rect.adjusted(12, 42 if self.preview_title else 12, -12, -12)
        if self._image.isNull():
            painter.drawText(area, Qt.AlignCenter, 'Chưa có ảnh')
            return
        size = self._image.size().scaled(int(area.width()), int(area.height()), Qt.KeepAspectRatio)
        target = QRectF(area.center().x()-size.width()/2, area.center().y()-size.height()/2,
                        size.width(), size.height())
        painter.setRenderHint(QPainter.SmoothPixmapTransform, False)
        painter.drawImage(target, self._image)

class QualitySummary(Card):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.values = {}
        self.labels = self.values
        layout = QGridLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setHorizontalSpacing(18); layout.setVerticalSpacing(7)
        for column, (name, caption) in enumerate((('Q', 'Q · Chất lượng / 100'), ('C', 'C · Tương phản'),
                                                 ('F', 'F · Độ phủ'), ('O', 'O · Nhất quán hướng'))):
            label = QLabel(caption)
            label.setObjectName('Secondary'); label.setWordWrap(True)
            layout.addWidget(label, 0, column)
            value = QLabel('—')
            value.setObjectName('metric_'+name)
            value.setAccessibleName(caption)
            font = value.font(); font.setPixelSize(32 if name == 'Q' else 27)
            font.setWeight(font.Weight.DemiBold); value.setFont(font)
            layout.addWidget(value, 1, column)
            layout.setColumnStretch(column, 1)
            self.values[name] = value
        self.verdict = QLabel('Chưa có ảnh')
        self.verdict.setObjectName('Secondary')
        self.verdict.setWordWrap(True)
        layout.addWidget(self.verdict, 2, 0, 1, 4)

    def set_quality(self, quality, threshold):
        for name, label in self.values.items():
            value = float(getattr(quality, name))
            label.setText(f'{value:.1f}' if name == 'Q' else f'{value:.3f}')
        passed = quality.usable and quality.Q >= threshold
        self.verdict.setText(('Đạt ngưỡng Q' if passed else 'Cần thu lại')+f' · Ngưỡng {threshold:g}')
        self.verdict.setAccessibleDescription('Đánh giá chất lượng ảnh, không phải xác minh danh tính')
    update_quality = set_quality

    def clear(self):
        for label in self.values.values(): label.setText('—')
        self.verdict.setText('Chưa có ảnh')

