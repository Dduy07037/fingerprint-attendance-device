"""Real ELAN Qt interface. Business decisions remain in Application/Database.

One cancellable task runs at a time. Signals marshal results to the GUI thread;
closing waits for that task and discards late images and callbacks.
"""
import json
import os
from pathlib import Path
import threading
import subprocess
from datetime import datetime, timedelta, timezone
import numpy as np
from PySide6.QtCore import QObject, Signal, Slot, Qt, QTimer, QSignalBlocker, QPropertyAnimation, QEasingCurve
from PySide6.QtWidgets import (QMainWindow, QWidget, QFrame, QLabel, QVBoxLayout,
    QHBoxLayout, QGridLayout, QScrollArea, QStackedWidget, QLineEdit, QComboBox,
    QCheckBox, QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView,
    QMessageBox, QFileDialog, QDialog, QDialogButtonBox, QPlainTextEdit, QGraphicsOpacityEffect, QApplication)
from .design import COLORS, TIMING, icon, system_reduce_motion
from .ui_components import Card, Button, Scanner, ImagePreview, QualitySummary, Hero
from .sensor import diagnose, SensorError
from .image_quality import analyze
from .experiments import export_analysis, trial_plan

PROJECT_TITLE='Fingerprint Attendance Device with Image Quality Analysis'
ROOT=Path(__file__).resolve().parents[2]
PAGES={'Dashboard':'Trang chủ','Attendance':'Điểm danh vân tay','Quality Analysis':'Chất lượng ảnh',
       'Students':'Sinh viên','Enrollment':'Đăng ký vân tay','Sessions':'Buổi điểm danh',
       'Experiments':'Thực nghiệm','Settings':'Cài đặt'}
OPTIONS={'BASELINE':'Baseline','SCREENING':'Lọc chất lượng Q','pilot':'Pilot','evaluation':'Evaluation',
         'development':'Phát triển','NORMAL':'Bình thường','OFFSET':'Đặt lệch','PARTIAL':'Một phần'}
MESSAGES={'ATTENDANCE_RECORDED':'Đã ghi nhận điểm danh','DUPLICATE':'Đã điểm danh trong buổi này',
 'NO_MATCH':'Vân tay không khớp','MATCH':'Mẫu khớp','CANCELLED':'Đã hủy',
 'TEMPLATE_CHANGED':'Mẫu tham chiếu đã thay đổi. Cần quét lại.',
 'SESSION_CLOSED':'Buổi điểm danh đang đóng','UNKNOWN_SESSION':'Chưa có buổi điểm danh',
 'UNKNOWN_STUDENT':'Chưa có sinh viên','TEMPLATE_NOT_FOUND':'Chưa đăng ký mẫu vân tay',
 'ACQUISITION_FAILURE':'Chưa thu được ảnh','PROCESSING_FAILURE':'Ảnh chưa đủ thông tin so khớp',
 'ENROLLED':'Đã lưu mẫu vân tay','ENROLLMENT_FAILED':'Đăng ký chưa thành công',
 'ENROLLMENT_CANCELLED':'Đã hủy đăng ký',
 'SAMPLE_1_ACCEPTED_LIFT_AND_REPLACE_SAME_FINGER':'Đã nhận mẫu 1. Nhấc và đặt lại cùng ngón.',
 'SAMPLE_ACCEPTED':'Đã nhận mẫu. Nhấc tay trước lần thu tiếp theo.',
 'QUALITY_RETRY':'Chất lượng chưa đạt. Thu lại mẫu hiện tại.',
 'INCONSISTENT_SAMPLES_RETRY':'Mẫu chưa khớp với vân đã thu. Đặt lại gần tâm, cùng ngón.',
 'UNUSABLE_IMAGE_RETRY':'Vùng vân chưa đủ rõ. Thu lại mẫu hiện tại.',
 'ACQUISITION_FAILURE_RETRY':'Chưa thu được ảnh. Có thể thử lại.',
 'PROCESSING_FAILURE_RETRY':'Ảnh không hợp lệ. Thu lại mẫu hiện tại.'}


def explain_error(error):
    text=str(error)
    if '80070005' in text:
        return 'Chưa có quyền đọc RAW (0x80070005). Mở lại bằng START_PROJECT.bat và chấp thuận UAC.'
    if 'Capture timeout' in text:return 'Hết thời gian chờ ảnh. Nhấc ngón, chọn thu lại rồi đặt nhẹ phần giữa đầu ngón lên cảm biến.'
    if text.startswith('Capture failed: worker exit'):return 'Cảm biến chưa trả đủ ảnh. Chọn thu lại; nếu tiếp diễn, xem mã lỗi trong nhật ký.\n'+text
    translations={'Administrator login required':'Cần mở khóa quản trị',
        'Incorrect administrator password':'Mật khẩu chưa đúng','Use at least 8 characters':'Mật khẩu cần ít nhất 8 ký tự',
        'Passwords do not match':'Hai mật khẩu chưa khớp','Consent is required':'Cần đồng ý trước khi thu ảnh',
        'Participant consent is required':'Cần đồng ý trước khi lưu mẫu',
        'Consent to verification is required':'Cần đồng ý trước khi xác minh',
        'Start enrollment first':'Chưa bắt đầu đăng ký','Unknown student':'Không tìm thấy sinh viên',
        'Select pilot and confirm consent':'Chọn Pilot và xác nhận đồng ý',
        'Consent and ground truth confirmation required':'Cần xác nhận người và ngón thực tế'}
    if 'UNIQUE constraint' in text:return 'Mã này đã tồn tại'
    for raw,translated in translations.items():
        if raw in text:return translated
    if text.startswith('TEMPLATE_NOT_FOUND'):return MESSAGES['TEMPLATE_NOT_FOUND']
    return text[:600]


class TaskSignals(QObject):
    done=Signal(bool,object)
    phase=Signal(str)


class Window(QMainWindow):
    def __init__(self,app,auto_diagnose=True):
        super().__init__()
        self.app=app; self.auto_diagnose=auto_diagnose
        self.controls={}; self.fields=self.controls; self.checks={}; self.buttons={}
        self.pages={}; self.tables={}; self.scanners={}; self.results={}; self.nav_buttons={}
        self.action_buttons=[]; self.admin_buttons=[]; self.log_lines=[]
        self.selected_student=''; self.selected_session=''; self.current=''
        self.busy=False; self.closing=False; self.cancel=threading.Event(); self.draft=None
        self.readiness=None; self.job=None; self.worker=None; self.active_scanner=None; self.callback=None
        motion_saved=app.db.setting('ui_reduce_motion')
        self.reduced_motion=system_reduce_motion() if motion_saved is None else motion_saved=='1'
        self.reduced_transparency=app.db.setting('ui_reduce_transparency')=='1'
        self.setWindowTitle(PROJECT_TITLE+' — Group 14'); self.setMinimumSize(900,600)
        available=QApplication.primaryScreen().availableGeometry()
        self.resize(min(1380,available.width()-32),min(900,available.height()-48))
        self._build_shell(); self.refresh_all(); self.show_page('Dashboard',animate=False)
        self.set_reduce_motion(self.reduced_motion,persist=False)
        self.set_reduce_transparency(self.reduced_transparency,persist=False)
        if auto_diagnose:QTimer.singleShot(150,self.sensor_diagnostic)

    def label(self,text='',role='body'):
        label=QLabel(text); label.setProperty('role',role); label.setWordWrap(True)
        label.setObjectName({'pageTitle':'PageTitle','sectionTitle':'SectionTitle','caption':'Secondary','secondary':'Secondary','navGroup':'Eyebrow','brand':'Brand','number':'Number'}.get(role,'Body'))
        label.setTextInteractionFlags(Qt.TextSelectableByMouse); return label

    def _build_shell(self):
        root=QWidget(); root.setObjectName('AppRoot'); self.setCentralWidget(root)
        layout=QVBoxLayout(root); layout.setContentsMargins(0,0,0,0); layout.setSpacing(0)
        top=QFrame(); top.setObjectName('TopBar'); top.setFixedHeight(74)
        row=QHBoxLayout(top); row.setContentsMargins(22,12,22,12)
        mark=QLabel(); mark.setPixmap(icon('fingerprint',COLORS['primary'],32).pixmap(32,32)); row.addWidget(mark)
        brand=QVBoxLayout(); brand.setSpacing(2); brand.addWidget(self.label('FINGERPRINT LAB','brand'))
        brand.addWidget(self.label('Group 14','caption')); row.addLayout(brand); row.addStretch()
        self.sensor_badge=self.label('ELAN  /  Chưa kiểm tra','caption'); self.sensor_badge.setWordWrap(False)
        self.sensor_badge.setMinimumWidth(292); row.addWidget(self.sensor_badge)
        self.button(row,'Kiểm tra',self.sensor_diagnostic,'ghost',key='diagnose')
        self.button(row,'Nhật ký',self.show_log,'ghost'); layout.addWidget(top)
        body=QHBoxLayout(); body.setSpacing(0); layout.addLayout(body,1)
        self.sidebar=QFrame(); self.sidebar.setObjectName('Sidebar'); self.sidebar.setFixedWidth(224)
        side=QVBoxLayout(self.sidebar); side.setContentsMargins(12,20,12,16); side.setSpacing(6)
        self.group_labels=[]
        groups=[('ĐIỀU HƯỚNG',['Dashboard']),('CHỨC NĂNG',['Attendance','Quality Analysis']),
                ('CHUẨN BỊ',['Students','Enrollment','Sessions']),('NGHIÊN CỨU',['Experiments','Settings'])]
        glyphs=dict(zip(PAGES,['home','fingerprint','quality','students','enrollment','sessions','experiment','settings']))
        for group,names in groups:
            label=self.label(group,'navGroup'); side.addWidget(label); self.group_labels.append(label)
            for name in names:
                button=Button(PAGES[name],kind='ghost'); button.setObjectName('NavItem'); button.setProperty('nav',True); button.setCheckable(True)
                button.setIcon(icon(glyphs[name],COLORS['secondary'],20)); button.setMinimumHeight(40)
                button.setToolTip(PAGES[name]); button.setAccessibleName(PAGES[name])
                button.clicked.connect(lambda checked=False,page=name:self.show_page(page)); side.addWidget(button)
                self.nav_buttons[name]=button
        side.addStretch(); self.admin_label=self.label('Quản trị đang khóa','caption'); side.addWidget(self.admin_label)
        self.admin_login=self.button(side,'Mở khóa quản trị',self.login,'secondary')
        self.admin_lock=self.button(side,'Khóa quản trị',self.lock,'ghost'); body.addWidget(self.sidebar)
        workspace=QWidget(); workspace.setObjectName('Workspace'); work=QVBoxLayout(workspace)
        work.setContentsMargins(24,20,24,12); work.setSpacing(14)
        self.heading=self.label('','pageTitle'); work.addWidget(self.heading)
        self.stack=QStackedWidget(); self.stack.setObjectName('Page'); self.stack.setAttribute(Qt.WA_StyledBackground,True); work.addWidget(self.stack,1)
        self.status=self.label('ELAN RAW','caption'); work.addWidget(self.status); body.addWidget(workspace,1)
        self.context=Card(); self.context.setFixedWidth(240); ctx=QVBoxLayout(self.context)
        ctx.setContentsMargins(20,24,20,24); ctx.setSpacing(16); ctx.addWidget(self.label('Thiết bị & dữ liệu','sectionTitle'))
        self.context_sensor=self.label('ELAN\nChưa kiểm tra','secondary'); ctx.addWidget(self.context_sensor)
        self.count_labels={}
        for table,title in [('students','Sinh viên'),('templates','Mẫu vân tay'),('sessions','Buổi học'),('attendance','Điểm danh'),('trials','Lượt nghiên cứu')]:
            line=QHBoxLayout(); line.addWidget(self.label(title,'secondary')); line.addStretch()
            value=self.label('—','number'); line.addWidget(value); self.count_labels[table]=value; ctx.addLayout(line)
        ctx.addStretch(); ctx.addWidget(self.label('Ảnh gốc chỉ giữ trong bộ nhớ','caption')); body.addWidget(self.context)
        self.page_effect=QGraphicsOpacityEffect(self.stack); self.stack.setGraphicsEffect(self.page_effect)
        self.page_animation=QPropertyAnimation(self.page_effect,b'opacity',self)
        self.page_animation.setDuration(TIMING['normal']); self.page_animation.setEasingCurve(QEasingCurve.OutCubic)
        self.page_animation.finished.connect(lambda:self.page_effect.setEnabled(False))

    def button(self,layout,text,fn,kind='secondary',admin=False,key=None):
        button=Button(text,kind=kind); button.clicked.connect(lambda checked=False:self.guard(fn))
        layout.addWidget(button); self.action_buttons.append(button)
        if admin:self.admin_buttons.append(button)
        if key:self.buttons[key]=button
        return button

    def card(self,layout,title=None):
        card=Card(); box=QVBoxLayout(card); box.setContentsMargins(20,18,20,18); box.setSpacing(14)
        if title:box.addWidget(self.label(title,'sectionTitle'))
        layout.addWidget(card); return box

    def form(self,layout,fields):
        grid=QGridLayout(); grid.setHorizontalSpacing(16); grid.setVerticalSpacing(12)
        for i,(key,title,value,options) in enumerate(fields):
            box=QVBoxLayout(); box.setSpacing(6); box.addWidget(self.label(title,'caption'))
            if options is None:
                control=QLineEdit(str(value)); control.setClearButtonEnabled(True)
            else:
                control=QComboBox()
                for option in options:control.addItem(OPTIONS.get(str(option),str(option)),str(option))
                control.setCurrentIndex(max(0,control.findData(str(value))))
            control.setAccessibleName(title); control.setMinimumWidth(0)
            self.controls[key]=control; box.addWidget(control); grid.addLayout(box,i//2,i%2)
        grid.setColumnStretch(0,1); grid.setColumnStretch(1,1); layout.addLayout(grid)

    def actions(self,layout,items):
        row=QHBoxLayout(); row.setSpacing(8)
        for text,fn,kind,admin,key in items:self.button(row,text,fn,kind,admin,key)
        row.addStretch(); layout.addLayout(row)

    def advanced(self,layout):
        panel=QWidget(); box=QVBoxLayout(panel); box.setContentsMargins(0,8,0,8)
        toggle=Button('Thông số nghiên cứu',kind='ghost'); toggle.setCheckable(True)
        toggle.setIcon(icon('settings',COLORS['secondary'],16))
        def change(checked):
            panel.setVisible(checked); toggle.setText('Ẩn thông số nghiên cứu' if checked else 'Thông số nghiên cứu')
        toggle.clicked.connect(change); self.action_buttons.append(toggle)
        layout.addWidget(toggle,alignment=Qt.AlignLeft); layout.addWidget(panel); panel.hide()
        return box

    def consent(self,layout,key,text):
        check=QCheckBox(text); check.setAccessibleName(text); self.checks[key]=check; layout.addWidget(check)

    def scanner(self,layout,page):
        scanner=Scanner(); scanner.set_reduced_motion(self.reduced_motion); layout.addWidget(scanner); self.scanners[page]=scanner
        if self.readiness and not self.readiness.get('ready_for_capture'):scanner.set_state('UNAVAILABLE',self.sensor_short())
        elif self.auto_diagnose and self.readiness is None:scanner.set_state('UNAVAILABLE','Chưa kiểm tra quyền RAW')
        row=QHBoxLayout(); result=self.label('Chưa thu mẫu','secondary'); row.addWidget(result,1)
        self.button(row,'Dừng quét',self.stop_capture,'ghost',key='stop_'+page)
        layout.addLayout(row); self.results[page]=result

    def table(self,layout,page,columns):
        table=QTableWidget(0,len(columns)); table.setHorizontalHeaderLabels([title for key,title in columns])
        table._keys=[key for key,title in columns]; table.setMinimumHeight(210)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); table.verticalHeader().setVisible(False)
        table.setAlternatingRowColors(True); table.setSelectionBehavior(QAbstractItemView.SelectRows)
        table.setSelectionMode(QAbstractItemView.SingleSelection); table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setShowGrid(False); table.setSortingEnabled(True); layout.addWidget(table); self.tables[page]=table
        return table

    def fill(self,page,rows):
        if page not in self.tables:return
        table=self.tables[page]; block=QSignalBlocker(table); table.setSortingEnabled(False); table.setRowCount(len(rows))
        for i,row in enumerate(rows):
            for j,key in enumerate(table._keys):
                value=row.get(key,'')
                if key=='status':value={'OPEN':'Đang mở','CLOSED':'Đã đóng'}.get(value,value)
                if key=='fingerprint':value='Chưa đăng ký' if value=='NOT ENROLLED' else str(value)
                if key=='recorded_at' and value:value=datetime.fromisoformat(value).astimezone(timezone(timedelta(hours=7))).strftime('%d/%m %H:%M:%S')
                item=QTableWidgetItem(str(value)); item.setData(Qt.UserRole,row.get(key,'')); table.setItem(i,j,item)
        table.setSortingEnabled(True); del block

    def get(self,key):
        control=self.controls[key]
        value=control.currentData() if isinstance(control,QComboBox) else control.text()
        return str(value or '').strip()

    def set_value(self,key,value):
        control=self.controls[key]
        if isinstance(control,QComboBox):
            ix=control.findData(str(value)); control.setCurrentIndex(ix if ix>=0 else control.findText(str(value)))
        else:control.setText(str(value))

    def guard(self,fn):
        try:return fn()
        except Exception as error:
            self.write(explain_error(error)); QMessageBox.warning(self,'Chưa thực hiện được',explain_error(error))

    def write(self,text):
        self.log_lines.append(datetime.now().strftime('%H:%M:%S')+'  '+str(text)); self.status.setText(str(text).split('\n')[0])

    def show_page(self,name,animate=True):
        if self.busy:self.write('Đang xử lý. Dừng quét trước khi đổi trang.'); return
        if name not in PAGES:raise ValueError('Unknown page')
        if name not in self.pages:
            scroll=QScrollArea(); scroll.setWidgetResizable(True); scroll.setFrameShape(QFrame.NoFrame)
            scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); inner=QWidget(); inner.setObjectName('Page')
            inner.setAttribute(Qt.WA_StyledBackground,True); box=QVBoxLayout(inner)
            box.setContentsMargins(0,0,4,16); box.setSpacing(20); scroll.setWidget(inner)
            self.stack.addWidget(scroll); self.pages[name]=scroll
            getattr(self,'build_'+name.lower().replace(' ','_'))(box); box.addStretch(1)
        for scanner in self.scanners.values():scanner.stop()
        self.stack.setCurrentWidget(self.pages[name]); self.current=name; self.heading.setText(PAGES[name])
        for key,button in self.nav_buttons.items():button.setChecked(key==name)
        self.context.setVisible(self.width()>=1500 and name=='Dashboard')
        self.refresh_all(); self.pages[name].verticalScrollBar().setValue(0); self.page_animation.stop()
        if animate and not self.reduced_motion:
            self.page_effect.setEnabled(True)
            self.page_animation.setStartValue(.65); self.page_animation.setEndValue(1.); self.page_animation.start()
        else:self.page_effect.setOpacity(1.); self.page_effect.setEnabled(False)

    def build_dashboard(self,layout):
        layout.addWidget(Hero()); row=QHBoxLayout(); row.setSpacing(16)
        for title,description,target,glyph in [('Điểm danh vân tay','Xác minh 1:1 vào buổi học','Attendance','fingerprint'),
                                             ('Phân tích chất lượng','Ảnh gốc, vùng vân và C / F / O / Q','Quality Analysis','quality')]:
            card=Card(); box=QVBoxLayout(card); box.setContentsMargins(20,20,20,20); box.setSpacing(12)
            mark=QLabel(); mark.setPixmap(icon(glyph,COLORS['cyan'],28).pixmap(28,28)); box.addWidget(mark)
            box.addWidget(self.label(title,'sectionTitle')); box.addWidget(self.label(description,'secondary'))
            self.button(box,'Mở chức năng',lambda page=target:self.show_page(page),'primary'); row.addWidget(card,1)
        layout.addLayout(row); box=self.card(layout,'Chuẩn bị điểm danh')
        self.preparation_label=self.label('','secondary'); box.addWidget(self.preparation_label)
        self.actions(box,[('Sinh viên',lambda:self.show_page('Students'),'secondary',False,None),
            ('Đăng ký mẫu',lambda:self.show_page('Enrollment'),'secondary',False,None),('Buổi học',lambda:self.show_page('Sessions'),'secondary',False,None)])

    def build_students(self,layout):
        box=self.card(layout); self.form(box,[('student_id','Mã sinh viên','',None),('student_name','Họ tên','',None)])
        self.actions(box,[('Thêm sinh viên',self.add_student,'primary',True,None),('Lưu tên',self.update_student,'secondary',True,None),('Xóa',self.delete_student,'danger',True,None)])
        search=QLineEdit(); search.setPlaceholderText('Tìm mã hoặc họ tên'); search.textChanged.connect(self.refresh_students)
        self.controls['student_search']=search; layout.addWidget(search)
        self.table(layout,'Students',[('student_id','Mã sinh viên'),('name','Họ tên'),('fingerprint','Mẫu đã lưu')]).itemSelectionChanged.connect(self.select_student)

    def build_enrollment(self,layout):
        box=self.card(layout); self.form(box,[('en_sid','Sinh viên',self.selected_student,[])])
        details=self.advanced(box); self.form(details,[('en_method','Phương pháp','SCREENING',['SCREENING','BASELINE']),
            ('en_pid','Người tham gia','P01',None),('en_finger','Ngón tay','RI',None),('en_phase','Giai đoạn','pilot',['pilot','development','evaluation']),
            ('en_count','Số lần đặt ngón','6',['6','2'])])
        self.controls['en_sid'].currentIndexChanged.connect(self.sync_enrollment_student)
        self.controls['en_count'].currentIndexChanged.connect(self.update_controls)
        self.consent(box,'en_consent','Đồng ý thu và lưu mẫu vân tay cục bộ')
        self.actions(box,[('Bắt đầu đăng ký',self.start_enrollment,'primary',True,'en_start'),('Thu mẫu 1',self.capture_enrollment,'secondary',True,'en_capture'),
            ('Hủy đăng ký',self.cancel_enrollment,'ghost',True,'en_cancel'),('Xóa mẫu',self.delete_fingerprint,'danger',True,'en_delete')])
        self.scanner(layout,'Enrollment'); self.en_preview=ImagePreview(); layout.addWidget(self.en_preview)

    def build_attendance(self,layout):
        box=self.card(layout); self.form(box,[('at_sid','Sinh viên',self.selected_student,[]),('at_session','Buổi học',self.selected_session,[])])
        self.form(self.advanced(box),[('at_method','Phương pháp','SCREENING',['SCREENING','BASELINE']),('at_level','Ngưỡng xác minh','3',['1','3','5'])])
        self.at_prerequisite=self.label('','secondary'); box.addWidget(self.at_prerequisite)
        self.at_prepare=self.button(box,'Đăng ký mẫu',self.continue_attendance_preparation,'ghost')
        self.consent(box,'at_consent','Đồng ý thu ảnh để xác minh lần này')
        self.actions(box,[('Quét và điểm danh',self.attend,'primary',False,'at_scan'),('Lượt tiếp theo',self.next_attendance,'secondary',False,'at_next'),
            ('Xuất CSV',lambda:self.export_table('attendance'),'ghost',True,None)])
        for key in ('at_sid','at_session','at_method','at_level'):self.controls[key].currentIndexChanged.connect(self.attendance_selection_changed)
        self.scanner(layout,'Attendance'); self.table(layout,'Attendance',[('student_id','Sinh viên'),('recorded_at','Thời gian'),('score','Điểm khớp'),('session_id','Buổi học')])

    def build_quality_analysis(self,layout):
        top=QHBoxLayout(); top.setSpacing(20); capture=QVBoxLayout(); capture.setSpacing(8)
        self.scanner(capture,'Quality Analysis'); self.scanners['Quality Analysis'].set_compact(True)
        controls=QVBoxLayout(); controls.setSpacing(12); controls.addStretch()
        self.consent(controls,'q_consent','Đồng ý thu ảnh để phân tích')
        self.actions(controls,[('Thu và phân tích',self.quality_capture,'primary',False,'q_capture'),('Xóa ảnh',self.clear_previews,'secondary',False,'q_clear')])
        controls.addStretch(); top.addLayout(capture,1); top.addLayout(controls,1); layout.addLayout(top)
        self.q_summary=QualitySummary(); layout.addWidget(self.q_summary); row=QHBoxLayout(); row.setSpacing(12); self.q_previews=[]
        for title in ('Ảnh gốc 80 × 80','Gaussian 3 × 3','Mask vùng vân'):
            card=Card(); box=QVBoxLayout(card); box.setContentsMargins(12,12,12,12); box.addWidget(self.label(title,'caption'))
            image=ImagePreview(); box.addWidget(image); self.q_previews.append(image); row.addWidget(card,1)
        layout.addLayout(row)

    def build_sessions(self,layout):
        box=self.card(layout); self.form(box,[('session_id','Mã buổi','',None),('session_title','Tên buổi','',None)])
        self.actions(box,[('Tạo buổi',self.create_session,'primary',True,None),('Mở buổi',lambda:self.change_session('OPEN'),'secondary',True,None),('Đóng buổi',lambda:self.change_session('CLOSED'),'secondary',True,None)])
        self.table(layout,'Sessions',[('session_id','Mã buổi'),('title','Tên buổi'),('status','Trạng thái')]).itemSelectionChanged.connect(self.select_session)

    def build_experiments(self,layout):
        box=self.card(layout); self.form(box,[('ex_pid','Người thực tế','P01',None),('ex_finger','Ngón thực tế','RI',None),('ex_sid','Mã đối chiếu',self.selected_student,None),
            ('ex_phase','Giai đoạn','pilot',['pilot','evaluation']),('ex_method','Phương pháp','SCREENING',['SCREENING','BASELINE']),
            ('ex_level','Ngưỡng','3',['1','3','5']),('ex_condition','Cách đặt ngón','NORMAL',['NORMAL','OFFSET','PARTIAL'])])
        self.consent(box,'ex_consent','Đã đồng ý và xác nhận đúng người, ngón thực tế')
        self.actions(box,[('Xác minh',self.experiment,'primary',True,None),('Thu Q pilot',self.pilot_capture,'secondary',True,None)])
        self.actions(box,[('Phân tích / xuất',self.analysis,'secondary',True,None),('Lịch 1.440 lượt',self.plan,'ghost',True,None)])
        self.scanner(layout,'Experiments'); self.ex_output=QPlainTextEdit(); self.ex_output.setReadOnly(True); self.ex_output.setMinimumHeight(180); layout.addWidget(self.ex_output)

    def build_settings(self,layout):
        cfg=self.app.config(); box=self.card(layout,'Thông số nghiên cứu')
        self.form(box,[('set_q','Ngưỡng Q',cfg['q_threshold'],None),('set_l1','NCC mức 1',cfg['levels']['1'],None),('set_l3','NCC mức 3',cfg['levels']['3'],None),
            ('set_l5','NCC mức 5',cfg['levels']['5'],None),('set_note','Ghi chú hiệu chuẩn',cfg['calibration_note'],None)])
        box.addWidget(self.label('Ngưỡng tạm thời, chưa hiệu chuẩn','caption'))
        self.actions(box,[('Lưu cấu hình',self.save_settings,'primary',True,None),('Xuất nhật ký',lambda:self.export_table('events'),'secondary',True,None),('Xuất sinh viên',lambda:self.export_table('students'),'secondary',True,None)])
        box=self.card(layout,'Hiển thị'); reduced=QCheckBox('Giảm chuyển động'); reduced.setChecked(self.reduced_motion)
        reduced.toggled.connect(self.set_reduce_motion); box.addWidget(reduced)
        opaque=QCheckBox('Giảm độ trong suốt'); opaque.setChecked(self.reduced_transparency); opaque.toggled.connect(self.set_reduce_transparency); box.addWidget(opaque)
        location=QLineEdit(str(self.app.db.path)); location.setReadOnly(True); location.setMinimumWidth(0)
        location.setAccessibleName('Vị trí cơ sở dữ liệu'); location.setToolTip(str(self.app.db.path)); box.addWidget(location)
        self.actions(box,[('Tài liệu sử dụng',self.open_help,'secondary',False,None),('Kiểm tra cảm biến',self.sensor_diagnostic,'ghost',False,None),('Mở với quyền RAW',self.open_admin_launcher,'ghost',False,None)])

    def refresh_all(self):
        counts={name:self.app.db.query('SELECT COUNT(*) n FROM '+name)[0]['n'] for name in self.count_labels}
        for key,label in self.count_labels.items():label.setText(str(counts[key]))
        if hasattr(self,'preparation_label'):
            opened=len(self.app.db.query("SELECT 1 FROM sessions WHERE status='OPEN'"))
            self.preparation_label.setText(f"{counts['students']} sinh viên   /   {counts['templates']} mẫu   /   {opened} buổi đang mở")
        self.refresh_selectors(); self.refresh_students(); self.refresh_sessions(); self.refresh_attendance(); self.update_controls()

    def refresh_selectors(self):
        students=[r['student_id'] for r in self.app.db.students()]; sessions=[r['session_id'] for r in self.app.db.query('SELECT * FROM sessions ORDER BY session_id')]
        changed_attendance=False
        for key,values,selected in [('en_sid',students,self.selected_student),('at_sid',students,self.selected_student),('at_session',sessions,self.selected_session)]:
            if key not in self.controls:continue
            control=self.controls[key]; current=control.currentData(); block=QSignalBlocker(control); control.clear()
            for value in values:control.addItem(value,value)
            chosen=current if current in values else (selected if selected in values else (values[0] if values else ''))
            if key in ('at_sid','at_session') and current!=chosen:changed_attendance=True
            control.setCurrentIndex(control.findData(chosen)); del block
        self.sync_enrollment_student(); self.update_attendance_ready()
        if changed_attendance:self.attendance_selection_changed()

    def update_controls(self):
        for control in [*self.controls.values(),*self.checks.values()]:control.setEnabled(not self.busy)
        for button in self.action_buttons:button.setEnabled(not self.busy)
        for button in self.admin_buttons:button.setEnabled(self.app.admin and not self.busy)
        self.admin_login.setEnabled(not self.busy and not self.app.admin); self.admin_lock.setEnabled(not self.busy and self.app.admin)
        self.admin_label.setText('Quản trị đã mở' if self.app.admin else 'Quản trị đang khóa')
        for page,scanner in self.scanners.items():self.buttons['stop_'+page].setEnabled(self.busy and self.active_scanner is scanner)
        if 'en_capture' in self.buttons:
            active=self.draft is not None and not self.draft.done
            self.buttons['en_capture'].setEnabled(self.app.admin and active and not self.busy)
            total=self.draft.target_samples if active else int(self.get('en_count'))
            index=len(self.draft.samples)+1 if active else 1
            self.buttons['en_capture'].setText(f'Thu mẫu {index} / {total}')
            self.buttons['en_start'].setEnabled(self.app.admin and not active and not self.busy)
            for key,kind in (('en_capture','primary' if active else 'secondary'),('en_start','secondary' if active else 'primary')):
                self.buttons[key].kind=kind; self.buttons[key].update()
            self.buttons['en_cancel'].setEnabled(self.app.admin and active and not self.busy)
            self.buttons['en_delete'].setEnabled(self.app.admin and not active and not self.busy)
            for key in ('en_sid','en_method','en_pid','en_finger','en_phase','en_count'):self.controls[key].setEnabled(not self.busy and not active)
        self.update_attendance_ready()
        if not self.capture_allowed():
            for key in ('en_capture','q_capture','at_scan'):
                if key in self.buttons:self.buttons[key].setEnabled(False)

    def refresh_students(self):
        if 'Students' in self.tables:self.fill('Students',self.app.db.students(self.get('student_search')))

    def refresh_sessions(self):self.fill('Sessions',self.app.db.query('SELECT * FROM sessions ORDER BY session_id'))

    def refresh_attendance(self):
        if 'Attendance' in self.tables:self.fill('Attendance',self.app.db.query('SELECT * FROM attendance WHERE session_id=? ORDER BY id DESC',(self.get('at_session'),)))

    def select_student(self):
        table=self.tables['Students']; row=table.currentRow()
        if row<0 or not table.item(row,0):return
        sid=table.item(row,0).text(); self.set_value('student_id',sid); self.set_value('student_name',table.item(row,1).text()); self.use_student(sid)

    def use_student(self,sid):
        self.selected_student=sid
        for key in ('at_sid','en_sid','ex_sid'):
            if key in self.controls and not (key=='en_sid' and self.draft and not self.draft.done):self.set_value(key,sid)
        self.sync_enrollment_student()

    def select_session(self):
        table=self.tables['Sessions']; row=table.currentRow()
        if row>=0 and table.item(row,0):self.set_value('session_id',table.item(row,0).text()); self.use_session(table.item(row,0).text())

    def use_session(self,sid):
        self.selected_session=sid
        if 'at_session' in self.controls:self.set_value('at_session',sid)
        self.refresh_attendance()

    def sync_enrollment_student(self):
        if 'en_sid' not in self.controls or (self.draft and not self.draft.done):return
        sid=self.get('en_sid')
        if getattr(self,'participant_student',None)==sid:return
        self.participant_student=sid; rows=self.app.db.query('SELECT participant_id,finger FROM templates WHERE student_id=? LIMIT 1',(sid,))
        used={r['participant_id'] for r in self.app.db.query('SELECT participant_id FROM participants')}
        self.set_value('en_pid',rows[0]['participant_id'] if rows else next(f'P{i:02}' for i in range(1,10000) if f'P{i:02}' not in used))
        if rows:self.set_value('en_finger',rows[0]['finger'])
        self.checks['en_consent'].setChecked(False)

    def add_student(self):
        self.app.require_admin(); self.app.db.add_student(self.get('student_id'),self.get('student_name'))
        self.selected_student=self.get('student_id').upper(); self.refresh_all(); self.use_student(self.selected_student); self.write('Đã thêm sinh viên')

    def update_student(self):
        self.app.require_admin(); self.app.db.update_student(self.get('student_id'),self.get('student_name')); self.refresh_all(); self.write('Đã lưu họ tên')

    def confirm(self,title,text):return QMessageBox.question(self,title,text,QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes

    def delete_student(self):
        self.app.require_admin(); sid=self.get('student_id').upper()
        if self.draft and not self.draft.done and self.draft.sid==sid:raise ValueError('Hủy đăng ký đang dở trước khi xóa')
        if self.confirm('Xóa sinh viên','Xóa '+sid+' và các mẫu vân tay liên quan?'):self.app.db.delete_student(sid); self.refresh_all(); self.write('Đã xóa sinh viên')

    def start_enrollment(self):
        self.app.require_admin()
        if not self.checks['en_consent'].isChecked():raise ValueError('Participant consent is required')
        if not self.get('en_sid'):raise ValueError('Chưa chọn sinh viên')
        if self.draft and not self.draft.done:
            if not self.confirm('Đăng ký đang dở','Hủy các mẫu đang thu để bắt đầu lại?'):return
            self.draft.cancel()
        pid=self.app.db.participant(self.get('en_pid'),self.get('en_phase'),True)
        self.draft=self.app.enrollment(self.get('en_sid'),pid,self.get('en_finger'),self.get('en_method'),target_samples=int(self.get('en_count')))
        self.reset_scanner('Enrollment',self.enrollment_step()); self.results['Enrollment'].setText(f'Đã nhận 0 / {self.draft.target_samples} mẫu')
        self.en_preview.set_array(None); self.update_controls()

    def enrollment_step(self):
        draft=self.draft
        prompts=('Đặt giữa đầu ngón','Nhấc và đặt lại giữa ngón','Lệch trái rất nhẹ','Lệch phải rất nhẹ','Lệch lên rất nhẹ','Lệch xuống rất nhẹ')
        index=min(len(draft.qualities),draft.target_samples-1)
        return f'Mẫu {index+1} / {draft.target_samples} · {prompts[index]}. Giữ cùng ngón.'

    def capture_enrollment(self):
        self.app.require_admin()
        if not self.draft or self.draft.done:raise ValueError('Start enrollment first')
        self.capture_gate(); draft=self.draft; self.capture_error=''
        def work():
            try:image=self.app.capture(self.cancel,prompt=self.enrollment_step())
            except SensorError as error:
                if self.cancel.is_set():draft.cancel(); return None,('ENROLLMENT_CANCELLED',None)
                self.capture_error=str(error)
                return None,draft.acquisition_failure(str(error))
            self.report_phase('PROCESSING')
            if self.cancel.is_set():draft.cancel(); return None,('ENROLLMENT_CANCELLED',None)
            return image,draft.add(image,cancel=self.cancel)
        def done(value):
            image,(status,q)=value; text=MESSAGES.get(status,status)
            if status.startswith('ACQUISITION') and self.capture_error:text+='\n'+explain_error(self.capture_error)
            if q:text+=f'   Q {q.Q:.1f}'
            if status=='ENROLLED':text+=f'   {len(draft.qualities)} / {draft.target_samples}'
            elif not draft.done:text+=f'\nĐã nhận {len(draft.qualities)} / {draft.target_samples} mẫu   ·   Còn {draft.limit-draft.attempts} lượt thử cho mẫu hiện tại'
            self.results['Enrollment'].setText(text)
            phase=('SUCCESS' if status=='ENROLLED' else 'CANCELLED' if status=='ENROLLMENT_CANCELLED' else
                   'IDLE' if status in ('SAMPLE_1_ACCEPTED_LIFT_AND_REPLACE_SAME_FINGER','SAMPLE_ACCEPTED') else
                   'FAILED' if status=='ENROLLMENT_FAILED' else 'RETRY')
            self.scanners['Enrollment'].set_state(phase,self.enrollment_step() if not draft.done else MESSAGES.get(status,status))
            if image is not None and status!='ENROLLMENT_CANCELLED':self.en_preview.set_array(image)
            self.write(text); self.refresh_all()
        self.run(work,done,self.scanners['Enrollment'])

    def cancel_enrollment(self):
        if self.draft:self.draft.cancel()
        if 'Enrollment' in self.scanners:self.scanners['Enrollment'].set_state('CANCELLED','Đã hủy đăng ký')
        if 'Enrollment' in self.results:self.results['Enrollment'].setText('Đã hủy đăng ký. Các mẫu đang thu đã được bỏ.')
        self.update_controls()

    def delete_fingerprint(self):
        self.app.require_admin()
        if self.draft and not self.draft.done:raise ValueError('Hủy đăng ký đang dở trước khi xóa')
        if self.confirm('Xóa mẫu vân tay','Xóa cả hai phương pháp của sinh viên này trong ứng dụng?'):
            self.app.db.delete_templates(self.get('en_sid')); self.en_preview.set_array(None); self.refresh_all(); self.write('Đã xóa mẫu')

    def update_attendance_ready(self):
        if 'at_sid' not in self.controls:return
        sid,session,method=(self.get(key) for key in ('at_sid','at_session','at_method'))
        template=bool(self.app.db.query('SELECT 1 FROM templates WHERE student_id=? AND method=?',(sid,method)))
        opened=bool(self.app.db.query("SELECT 1 FROM sessions WHERE session_id=? AND status='OPEN'",(session,)))
        self.attendance_ready=bool(sid and template and opened)
        text='Sẵn sàng xác minh' if self.attendance_ready else ('Chưa chọn sinh viên' if not sid else ('Chưa có mẫu tham chiếu' if not template else 'Chọn một buổi đang mở'))
        self.at_prerequisite.setText(text); self.at_prepare.setVisible(not self.attendance_ready)
        self.at_prepare.setText('Đăng ký mẫu' if not template else 'Mở buổi học'); self.buttons['at_scan'].setEnabled(self.attendance_ready and not self.busy and self.capture_allowed())

    def attendance_selection_changed(self):
        if 'Attendance' in self.results:self.results['Attendance'].setText('Chưa quét cho lựa chọn này')
        if 'at_consent' in self.checks:self.checks['at_consent'].setChecked(False)
        if 'Attendance' in self.scanners:self.reset_scanner('Attendance')
        self.update_attendance_ready(); self.refresh_attendance()

    def continue_attendance_preparation(self):
        sid,session,method=(self.get(key) for key in ('at_sid','at_session','at_method'))
        if not self.app.db.query('SELECT 1 FROM templates WHERE student_id=? AND method=?',(sid,method)):
            self.show_page('Enrollment'); self.use_student(sid); self.set_value('en_method',method)
        else:
            self.show_page('Sessions')
            if session:self.set_value('session_id',session); self.use_session(session)

    def next_attendance(self):
        self.checks['at_consent'].setChecked(False); self.results['Attendance'].setText('Chưa thu mẫu'); self.reset_scanner('Attendance')

    def attend(self):
        if not self.checks['at_consent'].isChecked():raise ValueError('Consent to verification is required')
        self.update_attendance_ready()
        if not self.attendance_ready:raise ValueError(self.at_prerequisite.text())
        self.capture_gate(); sid,session,method,level=(self.get(key) for key in ('at_sid','at_session','at_method','at_level'))
        def done(result):
            text=sid+' / '+session+'\n'+self.result_text(result); self.results['Attendance'].setText(text)
            state='SUCCESS' if result['status']=='ATTENDANCE_RECORDED' else ('CANCELLED' if result['status']=='CANCELLED' else 'FAILED')
            self.scanners['Attendance'].set_state(state,MESSAGES.get(result['status'],result['status'])); self.write(text); self.refresh_all()
        self.run(lambda:self.app.authenticate(sid,session,method,int(level),self.cancel,progress=self.report_phase),done,self.scanners['Attendance'])

    def result_text(self,result):
        text=MESSAGES.get(result.get('status'),result.get('status',''))
        if result.get('score') is not None:text+=f"   NCC {result['score']:.3f} / {result['threshold']:.3f}"
        if result.get('Q') is not None:text+=f"   Q {result['Q']:.1f}"
        alignment=result.get('alignment')
        if alignment and alignment.get('reference_count')==6:
            count=sum(score>=result['threshold'] for score in alignment['reference_scores'])
            text+=f'\n{count} / 6 mẫu đạt ngưỡng · Cần ít nhất 2'
        if result.get('status')=='NO_MATCH':text+='\nNhấc tay và đặt lại gần tâm của ngón đã đăng ký.'
        if result.get('error'):text+='\n'+explain_error(result['error'])
        return text

    def create_session(self):
        self.app.require_admin(); self.app.db.create_session(self.get('session_id'),self.get('session_title'))
        self.selected_session=self.get('session_id').upper(); self.refresh_all(); self.use_session(self.selected_session); self.write('Đã tạo buổi, trạng thái đóng')

    def change_session(self,status):
        self.app.require_admin(); self.app.db.session_status(self.get('session_id'),status)
        self.selected_session=self.get('session_id').upper(); self.refresh_all(); self.use_session(self.selected_session); self.write('Đã mở buổi học' if status=='OPEN' else 'Đã đóng buổi học')

    def quality_capture(self):
        if not self.checks['q_consent'].isChecked():raise ValueError('Consent is required')
        self.capture_gate(); self.clear_previews()
        def work():
            image=self.app.capture(self.cancel)
            if self.cancel.is_set():raise SensorError('Đã hủy thu ảnh')
            self.report_phase('ANALYZING'); q,gray,mask=analyze(image)
            if self.cancel.is_set():raise SensorError('Đã hủy phân tích')
            return image,q,gray,mask
        def done(value):
            image,q,gray,mask=value; self.q_summary.set_quality(q,self.app.config()['q_threshold'])
            for preview,array in zip(self.q_previews,(image,gray.astype(np.uint8),mask.astype(np.uint8)*255)):preview.set_array(array)
            text=f'Đã phân tích   Q {q.Q:.1f}   {q.valid_blocks} block hướng hợp lệ'; self.results['Quality Analysis'].setText(text)
            self.scanners['Quality Analysis'].set_state('SUCCESS','Đã phân tích ảnh'); self.write(text)
        self.run(work,done,self.scanners['Quality Analysis'])

    def clear_previews(self):
        for preview in getattr(self,'q_previews',[]):preview.set_array(None)
        if hasattr(self,'q_summary'):self.q_summary.clear()
        if 'Quality Analysis' in self.results:self.results['Quality Analysis'].setText('Chưa thu mẫu')

    def experiment(self):
        self.app.require_admin()
        if not self.checks['ex_consent'].isChecked():raise ValueError('Consent and ground truth confirmation required')
        self.capture_gate(); self.app.db.participant(self.get('ex_pid'),self.get('ex_phase'),True)
        trial={'participant_id':self.get('ex_pid'),'actual_finger':self.get('ex_finger'),'phase':self.get('ex_phase'),'condition':self.get('ex_condition')}
        sid,method,level=self.get('ex_sid'),self.get('ex_method'),int(self.get('ex_level'))
        def done(result):
            text=self.result_text(result); self.ex_output.appendPlainText(text); self.results['Experiments'].setText(text)
            self.scanners['Experiments'].set_state('SUCCESS' if result['status']=='MATCH' else ('CANCELLED' if result['status']=='CANCELLED' else 'FAILED'),MESSAGES.get(result['status'],result['status'])); self.refresh_all()
        def work():
            result=self.app.authenticate(sid,method=method,level=level,cancel=self.cancel,trial=trial,progress=self.report_phase)
            result['_trial_recorded']=True
            return result
        self.run(work,done,self.scanners['Experiments'])

    def pilot_capture(self):
        self.app.require_admin()
        if not self.checks['ex_consent'].isChecked() or self.get('ex_phase')!='pilot':raise ValueError('Select pilot and confirm consent')
        self.capture_gate(); pid=self.app.db.participant(self.get('ex_pid'),'pilot',True); condition,finger=self.get('ex_condition'),self.get('ex_finger')
        def work():
            try:
                image=self.app.capture(self.cancel)
                if self.cancel.is_set():raise SensorError('Pilot capture cancelled')
                self.report_phase('ANALYZING'); q,_,_=analyze(image)
                if self.cancel.is_set():raise SensorError('Pilot capture cancelled')
                self.app.db.event('PILOT_QUALITY','SUCCESS',details={'participant_id':pid,'finger':finger,'condition':condition,**q.values()})
                return {'status':'PILOT_QUALITY_RECORDED','quality':q}
            except SensorError as error:
                self.app.db.event('PILOT_QUALITY','CANCELLED' if self.cancel.is_set() else 'ACQUISITION_FAILURE',details={'participant_id':pid,'condition':condition,'error':str(error)}); raise
        def done(result):
            q=result['quality']
            text=f'{pid}   {condition}   Q {q.Q:.2f}'; self.ex_output.appendPlainText(text); self.results['Experiments'].setText(text)
            self.scanners['Experiments'].set_state('SUCCESS','Đã ghi số liệu Q pilot')
        self.run(work,done,self.scanners['Experiments'])

    def analysis(self):
        self.app.require_admin(); folder=QFileDialog.getExistingDirectory(self,'Thư mục kết quả')
        if folder:self.run(lambda:export_analysis(self.app.db,folder),lambda result:self.ex_output.setPlainText(json.dumps(result,indent=2,ensure_ascii=False)),phase='PROCESSING')

    def plan(self):
        self.app.require_admin(); path,_=QFileDialog.getSaveFileName(self,'Lưu lịch thực nghiệm','trial_plan_NOT_COLLECTED.csv','CSV (*.csv)')
        if path:trial_plan(path); self.write('Đã tạo 1.440 ô lịch, chưa có kết quả đo')

    def save_settings(self):
        self.app.set_config(float(self.get('set_q')),[float(self.get('set_l'+str(level))) for level in (1,3,5)],self.get('set_note')); self.write('Đã lưu thông số nghiên cứu')

    def export_table(self,table):
        self.app.require_admin(); path,_=QFileDialog.getSaveFileName(self,'Xuất CSV',table+'.csv','CSV (*.csv)')
        if path:self.app.db.export(table,path); self.write('Đã xuất CSV')

    def login(self,password=None,repeat=None):
        if self.busy:return
        if password is None:
            dialog=QDialog(self); dialog.setWindowTitle('Mở khóa quản trị'); dialog.setMinimumWidth(360)
            box=QVBoxLayout(dialog); box.setContentsMargins(24,24,24,24); box.setSpacing(12)
            new=not self.app.db.setting('admin_password'); box.addWidget(self.label('Tạo mật khẩu quản trị' if new else 'Mật khẩu quản trị','sectionTitle'))
            first=QLineEdit(); first.setEchoMode(QLineEdit.Password); first.setAccessibleName('Mật khẩu'); box.addWidget(first); second=None
            if new:second=QLineEdit(); second.setEchoMode(QLineEdit.Password); second.setPlaceholderText('Nhập lại mật khẩu'); box.addWidget(second)
            buttons=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel); buttons.accepted.connect(dialog.accept); buttons.rejected.connect(dialog.reject); box.addWidget(buttons); first.setFocus()
            if dialog.exec()!=QDialog.Accepted:return
            password=first.text(); repeat=second.text() if second else None
        if not self.app.db.setting('admin_password') and repeat is not None and password!=repeat:raise ValueError('Passwords do not match')
        self.app.login(password); self.refresh_all(); self.write('Đã mở khóa quản trị')

    def lock(self):
        if self.busy:return
        if self.draft and not self.draft.done:self.draft.cancel()
        self.app.admin=False; self.update_controls(); self.write('Đã khóa quản trị')

    def capture_gate(self):
        if self.auto_diagnose and self.readiness is None:raise ValueError('Chưa hoàn tất kiểm tra cảm biến')
        if self.readiness and not self.readiness.get('ready_for_capture'):raise SensorError(self.sensor_short())

    def capture_allowed(self):
        return bool(self.readiness.get('ready_for_capture')) if self.readiness is not None else not self.auto_diagnose

    def reset_scanner(self,page,text=''):
        self.scanners[page].set_state('IDLE' if self.capture_allowed() else 'UNAVAILABLE',text if self.capture_allowed() else self.sensor_short())

    def sensor_short(self):
        value=self.readiness or {}
        if value.get('raw_open_hresult')=='0x80070005':return 'Thiếu quyền RAW (0x80070005)' if value.get('is_elevated') is False else 'Windows từ chối RAW (0x80070005)'
        return value.get('reason','Chưa kiểm tra cảm biến')

    def sensor_diagnostic(self):
        if self.busy:return
        self.sensor_badge.setText('ELAN  /  Đang kiểm tra')
        def done(value):
            self.readiness=value; ready=value.get('ready_for_capture',False); text='RAW đã mở, chưa thu mẫu' if ready else self.sensor_short()
            self.sensor_badge.setText('ELAN  /  '+text); units=value.get('units',[])
            self.context_sensor.setText((units[0]['model'] if units else 'Không tìm thấy thiết bị')+'\n'+text)
            for scanner in self.scanners.values():scanner.set_state('IDLE' if ready else 'UNAVAILABLE',text)
            self.write(text)
        self.run(diagnose,done,phase='PROCESSING')

    def open_admin_launcher(self):
        subprocess.Popen(['powershell.exe','-NoProfile','-File',str(ROOT/'tools'/'start_elan_admin.ps1'),
            '-DataDir',str(self.app.db.path.parent)],creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        self.write('Đã yêu cầu mở ELAN với cùng kho dữ liệu. Windows có thể hỏi UAC.')

    def open_help(self):
        path=ROOT/'reports'/'USER_GUIDE.pdf'; os.startfile(str(path if path.exists() else ROOT/'QUICK_START.md'))

    def show_log(self):
        dialog=QDialog(self); dialog.setWindowTitle('Nhật ký thao tác'); dialog.resize(760,480); box=QVBoxLayout(dialog)
        output=QPlainTextEdit(); output.setReadOnly(True); rows=self.app.db.query('SELECT timestamp,kind,status,student_id FROM events ORDER BY id DESC LIMIT 150')
        output.setPlainText('\n'.join(self.log_lines)+'\n\n'+'\n'.join(json.dumps(row,ensure_ascii=False) for row in rows)); box.addWidget(output)
        buttons=QDialogButtonBox(QDialogButtonBox.Close); buttons.rejected.connect(dialog.reject); box.addWidget(buttons); dialog.exec()

    def run(self,fn,callback,scanner=None,phase='WAITING'):
        if self.busy:return False
        self.busy=True; self.cancel.clear(); self.callback=callback; self.active_scanner=scanner
        if scanner:scanner.set_state(phase)
        self.job=TaskSignals(self); self.job.done.connect(self._complete,Qt.QueuedConnection); self.job.phase.connect(self._phase,Qt.QueuedConnection)
        self.update_controls(); job=self.job
        def work():
            try:job.done.emit(True,fn())
            except Exception as error:job.done.emit(False,error)
        self.worker=threading.Thread(target=work,daemon=True); self.worker.start(); return True

    def report_phase(self,state):
        if self.job:self.job.phase.emit(state)

    @Slot(str)
    def _phase(self,state):
        if self.active_scanner and not self.closing and not self.cancel.is_set():self.active_scanner.set_state(state)

    @Slot(bool,object)
    def _complete(self,ok,value):
        self.busy=False; scanner=self.active_scanner; callback=self.callback; self.active_scanner=None; self.callback=None
        if self.closing:self.finish_close(); return
        committed=ok and ((isinstance(value,dict) and (value.get('_trial_recorded') or value.get('status') in ('ATTENDANCE_RECORDED','PILOT_QUALITY_RECORDED'))) or
                          (isinstance(value,tuple) and len(value)==2 and isinstance(value[1],tuple) and value[1][0]=='ENROLLED'))
        if self.cancel.is_set() and not committed:
            if scanner:scanner.set_state('CANCELLED','Đã hủy')
            if self.current in self.results:self.results[self.current].setText('Đã hủy')
            if scanner is self.scanners.get('Enrollment'):
                if self.draft and not self.draft.done:self.draft.cancel()
                if hasattr(self,'en_preview'):self.en_preview.set_array(None)
            self.write('Đã hủy thao tác')
        elif ok:self.guard(lambda:callback(value))
        else:
            message=explain_error(value)
            if scanner:scanner.set_state('FAILED',message)
            self.write(message); QMessageBox.warning(self,'Chưa thực hiện được',message)
        if self.job:self.job.deleteLater(); self.job=None
        self.update_controls()

    def stop_capture(self):self.cancel.set(); self.write('Đang dừng thu ảnh…')

    def set_reduce_motion(self,value,persist=True):
        from .design import set_reduced_motion
        self.reduced_motion=bool(value)
        set_reduced_motion(bool(value))
        if persist:self.app.db.setting('ui_reduce_motion','1' if value else '0')
        if value:self.page_animation.stop(); self.page_effect.setOpacity(1.); self.page_effect.setEnabled(False)
        for scanner in self.scanners.values():scanner.set_reduced_motion(value)
        for button in self.findChildren(Button):
            if hasattr(button,'set_reduced_motion'):button.set_reduced_motion(value)

    def set_reduce_transparency(self,value,persist=True):
        from .design import set_reduced_transparency
        self.reduced_transparency=bool(value); set_reduced_transparency(bool(value))
        if persist:self.app.db.setting('ui_reduce_transparency','1' if value else '0')

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if not hasattr(self,'sidebar'):return
        compact=self.width()<1160; self.sidebar.setFixedWidth(68 if compact else 224)
        for page,button in self.nav_buttons.items():
            button.setText('' if compact else PAGES[page]); button.setAccessibleName(PAGES[page])
        for label in self.group_labels:label.setVisible(not compact)
        self.admin_label.setVisible(not compact); self.admin_login.setText('' if compact else 'Mở khóa quản trị')
        self.admin_login.setIcon(icon('lock',COLORS['secondary'],18)); self.admin_login.setToolTip('Mở khóa quản trị'); self.admin_lock.setVisible(not compact)
        self.context.setVisible(self.width()>=1500 and self.current=='Dashboard')

    def keyPressEvent(self,event):
        if event.key()==Qt.Key_Escape and self.busy:self.stop_capture(); event.accept()
        else:super().keyPressEvent(event)

    def closeEvent(self,event):
        if self.busy:self.closing=True; self.cancel.set(); event.ignore(); self.write('Đang dừng tác vụ trước khi đóng…')
        else:self.cleanup(); event.accept()

    def cleanup(self):
        self.page_animation.stop()
        for scanner in self.scanners.values():scanner.stop()
        if self.draft and not self.draft.done:self.draft.cancel()
        self.clear_previews()
        if hasattr(self,'en_preview'):self.en_preview.set_array(None)

    def finish_close(self):self.cleanup(); self.closing=False; self.close()
