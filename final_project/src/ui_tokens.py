"""Shared visual constants; safe for the Tk sensor worker (no Qt imports)."""
COLORS = {
    'background': '#10111C', 'workspace': '#151624', 'surface': '#1A1B2D',
    'elevated': '#242638', 'glass': '#302B48', 'primary': '#8B7CF6',
    'primary_hover': '#A094FF', 'cyan': '#55D9E4', 'text': '#F2F3FA',
    'secondary': '#A3A8BF', 'muted': '#858AA4', 'success': '#47C99A',
    'warning': '#EAC174', 'error': '#F07886', 'border': '#303247',
    'highlight': '#45465F', 'control_border': '#6E7190', 'ink': '#10111C',
}
COLORS.update(bg=COLORS['background'], card=COLORS['surface'], accent=COLORS['primary'])
SPACE = {'xs': 4, 'sm': 8, 'md': 12, 'lg': 16, 'xl': 20, 'card': 24, 'section': 32, 'page': 40}
RADIUS = {'input': 8, 'button': 8, 'card': 14, 'hero': 16, 'modal': 16}
TYPE = {'page': 30, 'section': 21, 'card': 17, 'body': 14, 'secondary': 13, 'label': 12, 'metric': 32}
TIMING = {'instant': 80, 'fast': 120, 'normal': 167, 'standard': 250, 'slow': 333, 'emphasis': 400, 'scan': 2200}
SPACING, FONTS, MOTION = SPACE, TYPE, TIMING
FONT_FAMILY = 'Segoe UI'
