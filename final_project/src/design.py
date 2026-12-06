"""Shared Qt palette, typography, spacing, motion and vector icons.

Internal tinted surfaces are a deliberate opaque glass fallback. Technical images
and data surfaces remain opaque; no whole-window alpha or runtime blur is used.
"""
from functools import lru_cache
import os
import weakref
from PySide6.QtCore import Qt, QByteArray, QRectF
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPalette, QPixmap, QPainter
from PySide6.QtSvg import QSvgRenderer
from .ui_tokens import COLORS, SPACE, RADIUS, TYPE, TIMING, SPACING, FONTS, MOTION, FONT_FAMILY
PREFERENCES = {'reduced_motion': False, 'reduced_transparency': False}
_MOTION_WIDGETS = weakref.WeakSet()

def system_reduce_motion():
    """Read Windows client-area animation preference; never change a setting.

    An explicit application preference can override this default. Unsupported
    platforms and failed queries return False rather than asserting an OS state.
    """
    if os.name != 'nt':
        return False
    import ctypes as ct
    try:
        api = ct.WinDLL('user32', use_last_error=True).SystemParametersInfoW
        api.argtypes = (ct.c_uint, ct.c_uint, ct.c_void_p, ct.c_uint)
        api.restype = ct.c_int
        enabled = ct.c_int(1)
        if not api(0x1042, 0, ct.byref(enabled), 0):
            return False
        return not bool(enabled.value)
    except (OSError, AttributeError):
        return False

def register_motion(widget):
    _MOTION_WIDGETS.add(widget)

def set_reduced_motion(enabled):
    PREFERENCES['reduced_motion'] = bool(enabled)
    for widget in list(_MOTION_WIDGETS):
        try: widget.set_reduced_motion(bool(enabled))
        except RuntimeError: pass

def set_reduced_transparency(enabled):
    PREFERENCES['reduced_transparency'] = bool(enabled)
    # Appearance toggles refresh the application style once, never per frame.
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance()
    if app is not None:
        app.setStyleSheet(stylesheet())
        for window in app.topLevelWidgets():
            window.update()

def stylesheet():
    c = COLORS
    navigation = c['surface'] if PREFERENCES['reduced_transparency'] else '#201E32'
    return f"""
QWidget {{ color: {c['text']}; font-family: "{FONT_FAMILY}"; font-size: 14px; }}
QMainWindow, QDialog {{ background: {c['background']}; }}
QWidget#Workspace, QWidget#Page {{ background: {c['workspace']}; }}
QFrame#Sidebar, QFrame#ContextPanel {{ background: {navigation}; border: 1px solid {c['border']}; border-radius: 14px; }}
QFrame#Card {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 14px; }}
QLabel {{ background: transparent; border: none; }}
QLabel#PageTitle {{ font-size: 30px; font-weight: 600; }}
QLabel#SectionTitle {{ font-size: 20px; font-weight: 600; }}
QLabel#HeroTitle {{ font-size: 22px; font-weight: 600; }}
QLabel#Brand {{ font-size: 18px; font-weight: 600; }}
QLabel#Number {{ font-size: 26px; font-weight: 600; }}
QLabel#Caption {{ color: {c['secondary']}; font-size: 12px; }}
QLabel#ScannerTitle {{ font-size: 17px; font-weight: 600; }}
QLabel#metric_Q {{ font-size: 32px; font-weight: 600; }}
QLabel#metric_C, QLabel#metric_F, QLabel#metric_O {{ font-size: 27px; font-weight: 600; }}
QLabel#Secondary, QLabel[muted="true"] {{ color: {c['secondary']}; font-size: 13px; }}
QLabel#Eyebrow {{ color: {c['muted']}; font-size: 11px; font-weight: 600; }}
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit {{
 background: {c['elevated']}; border: 1px solid {c['control_border']};
 border-radius: 8px; padding: 8px 11px; min-height: 22px; selection-background-color: {c['primary']}; selection-color: {c['ink']};
}}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {{
 border: 2px solid {c['primary']}; padding: 7px 10px;
}}
QLineEdit:disabled, QComboBox:disabled {{ color: {c['muted']}; background: {c['surface']}; border-color: {c['border']}; }}
QComboBox::drop-down {{ border: none; width: 28px; }}
QComboBox QAbstractItemView {{ background: {c['elevated']}; color: {c['text']}; selection-background-color: {c['glass']}; border: 1px solid {c['highlight']}; padding: 6px; outline: none; }}
QPushButton {{ background: {c['elevated']}; color: {c['text']}; border: 1px solid {c['control_border']}; border-radius: 8px; padding: 10px 16px; min-height: 18px; }}
QPushButton:hover {{ background: #303247; border-color: {c['primary']}; }}
QPushButton:pressed {{ background: {c['glass']}; }}
QPushButton:focus {{ border: 2px solid {c['primary']}; padding: 9px 15px; }}
QPushButton:disabled {{ background: {c['surface']}; color: {c['muted']}; border-color: {c['border']}; }}
QPushButton[nav="true"] {{ text-align: left; background: transparent; border-color: transparent; padding: 10px 12px; }}
QPushButton[nav="true"]:hover {{ background: {c['glass']}; }}
QPushButton[nav="true"][active="true"] {{ background: #393152; color: {c['text']}; border-left: 3px solid {c['primary']}; }}
QCheckBox {{ spacing: 9px; }}
QCheckBox::indicator {{ width: 17px; height: 17px; border: 1px solid {c['control_border']}; border-radius: 4px; background: {c['elevated']}; }}
QCheckBox::indicator:checked {{ background: {c['primary']}; border-color: {c['primary_hover']}; }}
QCheckBox::indicator:focus {{ border: 2px solid {c['cyan']}; }}
QTableView, QTreeView, QListView {{ background: {c['surface']}; alternate-background-color: #1E2033; border: 1px solid {c['border']}; border-radius: 10px; gridline-color: {c['border']}; selection-background-color: #3B3556; selection-color: {c['text']}; outline: 0; }}
QTableView::item, QTreeView::item {{ padding: 9px 10px; border-bottom: 1px solid #292B40; }}
QTableView::item:focus, QTreeView::item:focus {{ border: 1px solid {c['primary']}; }}
QHeaderView::section {{ background: {c['elevated']}; color: {c['secondary']}; padding: 11px 10px; border: none; border-bottom: 1px solid {c['highlight']}; font-size: 12px; font-weight: 600; }}
QTableCornerButton::section {{ background: {c['elevated']}; border: none; }}
QTextEdit, QPlainTextEdit {{ background: {c['surface']}; border: 1px solid {c['control_border']}; border-radius: 8px; padding: 12px; selection-background-color: {c['glass']}; }}
QScrollArea {{ border: none; background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 8px; margin: 4px 0; }}
QScrollBar::handle:vertical {{ background: #4B4C64; border-radius: 4px; min-height: 28px; }}
QScrollBar::handle:vertical:hover {{ background: #686A85; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
QScrollBar:horizontal {{ background: transparent; height: 8px; }}
QScrollBar::handle:horizontal {{ background: #4B4C64; border-radius: 4px; min-width: 28px; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0px; }}
QProgressBar {{ border: none; border-radius: 3px; background: {c['elevated']}; max-height: 6px; text-align: center; }}
QProgressBar::chunk {{ background: {c['cyan']}; border-radius: 3px; }}
QToolTip {{ background: {c['elevated']}; color: {c['text']}; border: 1px solid {c['highlight']}; padding: 7px; }}
QGroupBox {{ border: 1px solid {c['border']}; border-radius: 10px; margin-top: 16px; padding-top: 16px; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 14px; padding: 0 5px; color: {c['secondary']}; }}
"""

def apply_theme(qapp, reduced_transparency=None):
    global FONT_FAMILY
    if reduced_transparency is not None:
        PREFERENCES['reduced_transparency'] = bool(reduced_transparency)
    families = set(QFontDatabase.families())
    FONT_FAMILY = next((name for name in ('Segoe UI Variable Text', 'Segoe UI', 'Arial') if name in families), 'Sans Serif')
    qapp.setStyle('Fusion')
    font = QFont(FONT_FAMILY)
    font.setPixelSize(TYPE['body'])
    qapp.setFont(font)
    palette = QPalette()
    for role, color in ((QPalette.Window, 'workspace'), (QPalette.WindowText, 'text'),
                        (QPalette.Base, 'surface'), (QPalette.AlternateBase, 'elevated'),
                        (QPalette.Text, 'text'), (QPalette.Button, 'elevated'),
                        (QPalette.ButtonText, 'text'), (QPalette.Highlight, 'primary'),
                        (QPalette.HighlightedText, 'ink'), (QPalette.ToolTipBase, 'elevated'),
                        (QPalette.ToolTipText, 'text'), (QPalette.PlaceholderText, 'muted')):
        palette.setColor(role, QColor(COLORS[color]))
    palette.setColor(QPalette.Disabled, QPalette.Text, QColor(COLORS['muted']))
    palette.setColor(QPalette.Disabled, QPalette.ButtonText, QColor(COLORS['muted']))
    qapp.setPalette(palette)
    qapp.setStyleSheet(stylesheet())

_PATHS = {
 'home': '<path d="m3 10 9-7 9 7v10H3z"/><path d="M9 20v-7h6v7"/>',
 'fingerprint': '<path d="M4 12a8 8 0 0 1 16 0"/><path d="M7 13v-1a5 5 0 0 1 10 0v4"/><path d="M10 20c1-2 1-5 1-8a1 1 0 0 1 2 0c0 5 0 8 2 10"/><path d="M4 15c0 2 0 4-1 6M7 16c0 3-1 5-2 6M17 19l1 3M20 15v4"/>',
 'attendance': '<rect x="4" y="4" width="16" height="17" rx="3"/><path d="M8 2v4m8-4v4M4 9h16m-12 6 3 3 5-5"/>',
 'quality': '<path d="M4 19V5m0 14h17M8 15l4-5 4 2 4-7"/>',
 'students': '<circle cx="9" cy="8" r="3"/><path d="M3 21v-3a6 6 0 0 1 12 0v3m1-16a3 3 0 0 1 0 6m3 10v-3a6 6 0 0 0-2-4"/>',
 'enrollment': '<path d="M6 3H3v5m15-5h3v5M3 17v4h4m14-4v4h-4"/><path d="M7 12a5 5 0 0 1 10 0v5M10 19v-7a2 2 0 0 1 4 0v8"/>',
 'sessions': '<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M7 3v4m10-4v4M3 10h18m-13 4h2m4 0h2m-8 4h2"/>',
 'experiment': '<path d="M9 3h6m-5 0v6L4 19a1 1 0 0 0 1 2h14a1 1 0 0 0 1-2L14 9V3M7 15h10"/>',
 'settings': '<path d="m9 3-1 3-3 1-2 3 2 3v4l3 2 3-1 3 1 3-2v-4l2-3-2-3-3-1-1-3z"/><circle cx="11" cy="11" r="3"/>',
 'lock': '<rect x="5" y="10" width="14" height="11" rx="2"/><path d="M8 10V6a4 4 0 0 1 8 0v4m-4 5v2"/>',
 'unlock': '<rect x="5" y="10" width="14" height="11" rx="2"/><path d="M8 10V6a4 4 0 0 1 8-1m-4 10v2"/>',
 'sensor': '<rect x="5" y="3" width="14" height="18" rx="4"/><path d="M9 7h6m-6 4h6m-6 4h6"/>',
 'check': '<path d="m5 12 4 4L20 5"/>',
 'close': '<path d="m6 6 12 12M6 18 18 6"/>',
 'arrow': '<path d="M4 12h15m-6-6 6 6-6 6"/>',
 'chevron': '<path d="m9 5 7 7-7 7"/>',
 'search': '<circle cx="10" cy="10" r="6"/><path d="m15 15 6 6"/>',
 'plus': '<path d="M12 4v16M4 12h16"/>',
 'trash': '<path d="M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7"/>',
 'edit': '<path d="m4 16-1 5 5-1L20 8l-4-4zM13 7l4 4"/>',
 'export': '<path d="M12 3v12m-4-4 4 4 4-4M4 16v5h16v-5"/>',
 'info': '<circle cx="12" cy="12" r="9"/><path d="M12 11v6m0-10v1"/>',
 'menu': '<path d="M4 6h16M4 12h16M4 18h16"/>',
 'log': '<path d="M5 3h14v18H5zM8 7h8m-8 5h8m-8 5h5"/>',
 'warning': '<path d="m12 3 10 18H2zM12 9v5m0 3v1"/>',
 'refresh': '<path d="M20 7v5h-5M4 17v-5h5"/><path d="M6 6a8 8 0 0 1 13 2M18 18A8 8 0 0 1 5 16"/>',
}

def svg_bytes(name, color=None):
    body = _PATHS.get(name, _PATHS['fingerprint'])
    return QByteArray((f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color or COLORS["text"]}" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round">{body}</svg>').encode())

@lru_cache(maxsize=160)
def icon(name, color=None, size=20):
    result = QIcon()
    renderer = QSvgRenderer(svg_bytes(name, color))
    for ratio in (1, 2, 3):
        pixmap = QPixmap(size * ratio, size * ratio)
        pixmap.fill(Qt.transparent)
        pixmap.setDevicePixelRatio(ratio)
        painter = QPainter(pixmap)
        renderer.render(painter, QRectF(0, 0, size, size))
        painter.end()
        result.addPixmap(pixmap)
    return result

