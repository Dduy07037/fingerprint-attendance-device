"""Multi-view enrollment; old template survives incomplete/failed replacement."""
import json
import sqlite3
from time import perf_counter
from .database import identifier, now
from .fingerprint_matcher import extract,compare,pack,MATCHER_VERSION,PAIR_THRESHOLD,MIN_OVERLAP,REFERENCE_COUNTS
from .image_quality import analyze,QUALITY_VERSION
from .privacy import protect


class Enrollment:
    def __init__(self,db,sid,pid,finger,method,q_threshold=55,max_attempts=3,target_samples=6):
        if type(target_samples) is not int or target_samples not in REFERENCE_COUNTS:
            raise ValueError('Enrollment requires 2 or 6 separately captured samples')
        self.db,self.sid,self.pid = db,identifier(sid),identifier(pid)
        self.finger,self.method = finger.strip().upper(),method
        if not self.finger or len(self.finger)>24 or method not in ('BASELINE','SCREENING'):
            raise ValueError('Invalid finger or enrollment method')
        if not db.query('SELECT 1 FROM students WHERE student_id=?',(self.sid,)):
            raise ValueError('Unknown student')
        if not db.query('SELECT 1 FROM participants WHERE participant_id=?',(self.pid,)):
            raise ValueError('Register participant consent first')
        other=db.query('SELECT participant_id,finger FROM templates WHERE student_id=? AND method<>?',(self.sid,method))
        if other and (other[0]['participant_id'],other[0]['finger'])!=(self.pid,self.finger):
            raise ValueError('Both methods must use the same participant and finger; delete both fingerprints before reassigning this student')
        self.threshold,self.limit=q_threshold,max_attempts
        self.target_samples=target_samples
        self.samples,self.qualities,self.attempts=[],[],0
        self.pair_scores=[]
        self.done=False
        self.started=perf_counter()
        db.event('ENROLLMENT_START','STARTED',self.sid,{'method':method,'participant':pid,'sample_count':target_samples,'matcher':MATCHER_VERSION})

    def add(self,image,cancel=None):
        if self.done:
            raise ValueError('Enrollment already finished')
        def stop_requested():
            return cancel is not None and cancel.is_set()
        def cancelled(q=None):
            self.cancel()
            return 'ENROLLMENT_CANCELLED',q
        if stop_requested():
            return cancelled()
        if self.db.query("SELECT 1 FROM trials WHERE phase='evaluation' LIMIT 1"):
            self.finish('ENROLLMENT_FAILED',{'cause':'EVALUATION_FROZEN'})
            raise ValueError('Evaluation started: templates frozen to prevent changing references mid-study')
        self.attempts+=1
        try:
            q,_,_=analyze(image)
        except ValueError as exc:
            if stop_requested():
                return cancelled()
            return self.reject('PROCESSING_FAILURE_RETRY',error=str(exc))
        if stop_requested():
            return cancelled(q)
        if self.method=='SCREENING' and (not q.usable or q.Q<self.threshold):
            return self.reject('QUALITY_RETRY',q)
        try:
            sample=extract(image)
        except ValueError:
            if stop_requested():
                return cancelled(q)
            return self.reject('UNUSABLE_IMAGE_RETRY',q)
        if stop_requested():
            return cancelled(q)
        if self.samples:
            pair=compare(self.samples[0],sample)
            if stop_requested():
                return cancelled(q)
            if pair.score<PAIR_THRESHOLD:
                return self.reject('INCONSISTENT_SAMPLES_RETRY',q)
            support=pair.score
            if len(self.samples)>1:
                # Every new view needs the fixed anchor AND another accepted
                # acquisition. Do not allow a chain of drifting reference views.
                scores=[]
                for previous in self.samples[1:]:
                    scores.append(compare(previous,sample).score)
                    if stop_requested():return cancelled(q)
                support=max(scores)
                if support<PAIR_THRESHOLD:
                    return self.reject('INCONSISTENT_SAMPLES_RETRY',q)
            self.pair_scores.append(min(pair.score,support))
        accepted=[*self.samples,sample]
        if len(accepted)==self.target_samples:
            encrypted=protect(pack(accepted),self.db.mode)
            if stop_requested():
                return cancelled(q)
            config=json.dumps({'q_version':QUALITY_VERSION,'q_threshold':self.threshold,'pair_threshold':PAIR_THRESHOLD,'max_attempts_per_sample':self.limit,'sample_count':self.target_samples,'matcher':MATCHER_VERSION,'minimum_overlap':MIN_OVERLAP,'required_matches':2 if self.target_samples==6 else 1},sort_keys=True)
            try:
                if stop_requested():
                    return cancelled(q)
                self.db.save_template((self.sid,self.method,self.pid,self.finger,encrypted,now(),self.qualities[0].Q,q.Q,min(self.pair_scores),MATCHER_VERSION,config))
            except (ValueError,sqlite3.IntegrityError) as exc:
                self.finish('ENROLLMENT_FAILED',{'cause':str(exc)})
                raise
            self.qualities.append(q)
            self.finish('ENROLLED',{'pair_score':min(self.pair_scores),'qualities':[v.Q for v in self.qualities]})
            return 'ENROLLED',q
        self.samples.append(sample)
        self.qualities.append(q)
        self.attempts=0
        status='SAMPLE_1_ACCEPTED' if len(self.samples)==1 else 'SAMPLE_ACCEPTED'
        self.db.event('ENROLLMENT_SAMPLE',status,self.sid,{'Q':q.Q,'method':self.method,'sample_index':len(self.samples),'sample_count':self.target_samples})
        return ('SAMPLE_1_ACCEPTED_LIFT_AND_REPLACE_SAME_FINGER' if len(self.samples)==1 else status),q

    def reject(self,status,q=None,error=''):
        self.db.event('ENROLLMENT_SAMPLE',status,self.sid,{'attempt':self.attempts,'sample_index':len(self.samples)+1,'sample_count':self.target_samples,'method':self.method,'Q':q.Q if q else None,'error':str(error)[:1500]})
        if self.attempts>=self.limit:
            self.finish('ENROLLMENT_FAILED',{'cause':status})
            return 'ENROLLMENT_FAILED',q
        return status,q

    def acquisition_failure(self,error):
        if self.done:
            raise ValueError('Enrollment already finished')
        self.attempts+=1
        return self.reject('ACQUISITION_FAILURE_RETRY',error=error)

    def finish(self,status,details=None):
        if self.done:
            return
        self.done=True
        self.db.event('ENROLLMENT_FINAL',status,self.sid,{'method':self.method,'sample_count':self.target_samples,'accepted_samples':len(self.qualities),'matcher':MATCHER_VERSION,'total_ms':(perf_counter()-self.started)*1000,**(details or {})})
        self.samples.clear()

    def cancel(self):
        self.finish('ENROLLMENT_CANCELLED')
