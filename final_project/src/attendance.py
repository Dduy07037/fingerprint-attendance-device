"""Application service: sensor capture -> computed match -> conditional attendance.

No GUI/CLI operation accepts a caller-supplied matched=True flag.
"""
from dataclasses import asdict
import json
import math
from time import perf_counter
import uuid
from .database import identifier,now
from .enrollment import Enrollment
from .fingerprint_matcher import verify,unpack,LEVELS,SUPPORTED_VERSIONS
from .image_quality import analyze,QUALITY_VERSION
from .privacy import check_password,password_record,unprotect
from .sensor import SensorError


class Application:
    def __init__(self,db,sensor):
        if db.mode!=sensor.mode:
            raise ValueError('Sensor and database mode mismatch')
        self.db,self.sensor,self.admin=db,sensor,False

    def login(self,password):
        record=self.db.setting('admin_password')
        if not record:
            self.db.setting('admin_password',password_record(password))
            self.admin=True
        else:
            self.admin=check_password(password,record)
        if not self.admin:
            raise PermissionError('Incorrect administrator password')

    def require_admin(self):
        if not self.admin:
            raise PermissionError('Administrator login required')

    def config(self):
        saved=self.db.setting('research_config')
        return json.loads(saved) if saved else {'q_threshold':55.0,'levels':{str(k):v for k,v in LEVELS.items()},'calibrated':False,'calibration_note':'Engineering defaults; real calibration pending'}

    def set_config(self,q,levels,note):
        self.require_admin()
        try:
            q=float(q)
            values=[float(x) for x in levels]
        except (TypeError,ValueError,OverflowError) as exc:
            raise ValueError('Require numeric Q and exactly three finite matching thresholds') from exc
        if len(values)!=3 or not all(math.isfinite(x) for x in [float(q),*values]) or not (0<=float(q)<=100 and -1<values[0]<values[1]<values[2]<=1):
            raise ValueError('Require 0<=Q<=100 and -1 < L1 < L3 < L5 <=1')
        saved=json.dumps({'q_threshold':float(q),'levels':dict(zip(('1','3','5'),values)),'calibrated':False,'calibration_note':str(note or '')[:1000]})
        with self.db.connect() as connection:
            connection.execute('BEGIN IMMEDIATE')
            if connection.execute("SELECT 1 FROM trials WHERE phase='evaluation' LIMIT 1").fetchone():
                raise ValueError('Evaluation has started: configuration is frozen; use a new study database for changes')
            connection.execute("INSERT INTO settings VALUES ('research_config',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(saved,))
        self.db.event('CONFIG','UPDATED',details=self.config())

    def enrollment(self,sid,pid,finger,method,target_samples=6):
        self.require_admin()
        if self.db.query("SELECT 1 FROM trials WHERE phase='evaluation' LIMIT 1"):
            raise ValueError('Evaluation started: templates frozen to prevent changing references mid-study')
        return Enrollment(self.db,sid,pid,finger,method,self.config()['q_threshold'],target_samples=target_samples)

    def capture(self,cancel=None,prompt=''):
        if prompt:return self.sensor.capture(cancel=cancel,prompt=prompt)
        return self.sensor.capture(cancel=cancel)

    def authenticate(self,sid,session=None,method='SCREENING',level=3,cancel=None,trial=None,progress=None):
        def report_phase(phase):
            if callable(progress):
                try:progress(phase)
                except Exception:pass  # Display observers cannot change verification.
        if trial is not None and session is not None:
            raise ValueError('Research trials cannot record attendance; omit the attendance session')
        sid=identifier(sid)
        if level not in (1,3,5) or method not in ('BASELINE','SCREENING'):
            raise ValueError('Invalid method or level')
        if session is not None:
            session=identifier(session)
            error=self.db.precheck(sid,session)
            if error:
                self.db.event('ATTENDANCE',error,sid)
                return {'status':error}
        template=self.db.template(sid,method)
        if template['version'] not in SUPPORTED_VERSIONS:
            raise ValueError('Unsupported template algorithm version; re-enroll')
        samples=unpack(unprotect(template['template'],self.db.mode))
        if template['version']=='masked-ncc-v1' and len(samples)!=2:
            raise ValueError('Invalid legacy template sample count')
        matcher_version=template['version']
        config=self.config()
        threshold=float(config['levels'][str(level)])
        record=None
        if trial is not None:
            self.require_admin()
            if not isinstance(trial,dict):
                raise ValueError('Enter research trial participant, finger, phase and condition')
            pid=identifier(trial.get('participant_id'))
            participant=self.db.query('SELECT * FROM participants WHERE participant_id=?',(pid,))
            target=self.db.query('SELECT * FROM participants WHERE participant_id=?',(template['participant_id'],))
            phase=trial.get('phase')
            if phase not in ('pilot','evaluation') or not participant or participant[0]['phase']!=phase or not target or target[0]['phase']!=phase:
                raise ValueError('Claimed template and actual participant must belong to the selected phase')
            actual_finger=str(trial.get('actual_finger') or '').strip().upper()
            condition=trial.get('condition')
            if not actual_finger or condition not in ('NORMAL','OFFSET','PARTIAL'):
                raise ValueError('Missing actual finger or invalid condition')
            truth='GENUINE' if (pid,actual_finger)==(template['participant_id'],template['finger']) else 'IMPOSTOR'
            # Keep the actual enrollment policy in the research snapshot. Current
            # settings alone can mislabel old references after a pilot Q change.
            enrollment_policy=json.loads(template['config'])
            record=dict(trial_id=uuid.uuid4().hex,timestamp=now(),phase=phase,participant_id=pid,actual_finger=actual_finger,claimed_id=sid,method=method,level=level,condition=condition,truth=truth,status='',score=None,threshold=threshold,Q=None,acquisition_ms=0.,analysis_ms=0.,matching_ms=0.,total_ms=0.,mode=self.db.mode,config=json.dumps({'matcher':matcher_version,'sample_count':len(samples),'quality':QUALITY_VERSION,**config,'enrollment_policy':enrollment_policy},sort_keys=True),error='')
        start=perf_counter()
        image,q,result=None,None,None
        acq=analysis_time=matching_time=0.
        error=''
        tick=perf_counter()
        try:
            image=self.capture(cancel)
            if cancel is not None and cancel.is_set():
                raise SensorError('Capture cancelled; no verification or attendance recorded')
            acq=(perf_counter()-tick)*1000
        except SensorError as exc:
            acq=(perf_counter()-tick)*1000
            status='CANCELLED' if cancel is not None and cancel.is_set() else 'ACQUISITION_FAILURE'
            error=str(exc)
        else:
            try:
                report_phase('PROCESSING')
                tick=perf_counter()
                q,_,_=analyze(image)
                analysis_time=(perf_counter()-tick)*1000
                report_phase('MATCHING')
                tick=perf_counter()
                result=verify(samples,image,version=matcher_version)
                matching_time=(perf_counter()-tick)*1000
                status='MATCH' if result.score>=threshold else 'NO_MATCH'
            except ValueError as exc:
                status,error='PROCESSING_FAILURE',str(exc)
            if cancel is not None and cancel.is_set():
                status,error='CANCELLED','Verification cancelled; no attendance recorded'
            if status=='MATCH' and session:
                status=self.db.commit_verified(sid,session,result.score,threshold,reference=(method,template['created_at']))
        total=(perf_counter()-start)*1000
        values={'status':status,'score':result.score if result else None,'threshold':threshold,'Q':q.Q if q else None,'acquisition_ms':acq,'analysis_ms':analysis_time,'matching_ms':matching_time,'total_ms':total,'error':error,'method':method,'level':level,'matcher':matcher_version,'sample_count':len(samples)}
        self.db.event('ATTENDANCE' if session else 'VERIFICATION',status,sid,values)
        if record:
            record.update({k:values[k] for k in ('status','score','Q','acquisition_ms','analysis_ms','matching_ms','total_ms','error')})
            self.db.trial(record)
        return {**values,'image':image,'quality':q,'alignment':asdict(result) if result else None}
