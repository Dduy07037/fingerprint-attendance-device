"""Run the local GUI, read-only sensor diagnostic, or student/session CLI."""
import argparse
import getpass
import json
import sys
from pathlib import Path
from src.database import Database
from src.attendance import Application
from src.sensor import ElanSensor,diagnose

ROOT=Path(__file__).resolve().parent


def main():
    # All CLI JSON uses UTF-8, including Vietnamese names when stdout is piped.
    # pythonw can have no standard streams; GUI startup must still work.
    for stream in (sys.stdout,sys.stderr):
        reconfigure=getattr(stream,'reconfigure',None)
        if callable(reconfigure):
            reconfigure(encoding='utf-8')
    p=argparse.ArgumentParser(description='Fingerprint Attendance Device with Image Quality Analysis — ELAN')
    p.add_argument('--diagnose',action='store_true',help='Enumerate sensor and open/close RAW; no capture')
    p.add_argument('--data-dir',type=Path,default=ROOT/'data'/'private')
    sub=p.add_subparsers(dest='command')
    st=sub.add_parser('student');st.add_argument('action',choices=['add','list','update','delete']);st.add_argument('id',nargs='?');st.add_argument('--name',default='')
    se=sub.add_parser('session');se.add_argument('action',choices=['create','list','open','close']);se.add_argument('id',nargs='?')
    args=p.parse_args()
    if args.command and args.action!='list' and not args.id:
        p.error('student/session ID is required for this action')
    if args.diagnose:
        print(json.dumps(diagnose(),indent=2,ensure_ascii=False));return
    sensor=ElanSensor()
    db=Database(args.data_dir/'elan_research.db',sensor.mode)
    app=Application(db,sensor)
    if args.command:
        app.login(getpass.getpass('Administrator password (first use creates it): '))
        if args.command=='student':
            if args.action=='list':print(json.dumps(db.students(),indent=2,ensure_ascii=False))
            elif args.action=='add':db.add_student(args.id,args.name)
            elif args.action=='update':db.update_student(args.id,args.name)
            else:db.delete_student(args.id)
        else:
            if args.action=='list':print(json.dumps(db.query('SELECT * FROM sessions'),indent=2))
            elif args.action=='create':db.create_session(args.id)
            else:db.session_status(args.id,'OPEN' if args.action=='open' else 'CLOSED')
        return
    from PySide6.QtWidgets import QApplication
    from src.design import apply_theme
    from src.gui import Window
    qapp=QApplication.instance() or QApplication(sys.argv)
    apply_theme(qapp)
    window=Window(app)
    window.show()
    qapp.exec()


if __name__=='__main__':main()
