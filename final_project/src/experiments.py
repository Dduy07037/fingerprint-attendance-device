"""Transparent denominators and data checks; no invented biometric outcomes."""
import csv
import json
import math
from pathlib import Path
import random
import statistics
from PIL import Image,ImageDraw


def rate(n,d):
    return n/d if d else None


def validated_trials(rows):
    """Keep corrupt/duplicate records visible in errors, out of derived metrics.

    The raw trials CSV is still exported unchanged. A malformed database record
    must not turn an analysis into a crash, NaN, or a spurious performance claim.
    """
    valid=[]
    errors=[]
    seen=set()
    for row in rows:
        trial_id=str(row.get('trial_id',''))
        issues=[]
        if not trial_id:
            issues.append('Missing trial ID')
        elif trial_id in seen:
            issues.append('Duplicate trial ID: '+trial_id)
        seen.add(trial_id)
        if row.get('status') not in ('MATCH','NO_MATCH','ACQUISITION_FAILURE','PROCESSING_FAILURE','CANCELLED'):
            issues.append('Unexpected trial status: '+trial_id)
        if row.get('truth') not in ('GENUINE','IMPOSTOR'):
            issues.append('Invalid ground truth: '+trial_id)
        if row.get('phase') not in ('pilot','evaluation') or row.get('mode') not in ('SIMULATION','REAL_ELAN_EXPERIMENTAL'):
            issues.append('Invalid phase or mode: '+trial_id)
        if row.get('method') not in ('BASELINE','SCREENING') or row.get('level') not in (1,3,5,'1','3','5') or not isinstance(row.get('config'),str):
            issues.append('Invalid configuration: '+trial_id)
        if 'condition' in row and row['condition'] not in ('NORMAL','OFFSET','PARTIAL'):
            issues.append('Invalid placement condition: '+trial_id)
        for field,low,high in (('score',-1,1),('Q',0,100),('threshold',-1,1)):
            value=row.get(field)
            if value is None:
                if field=='score' and row.get('status') in ('MATCH','NO_MATCH'):
                    issues.append('Missing decision score: '+trial_id)
                continue
            try:
                number=float(value)
                if not math.isfinite(number) or not low<=number<=high:
                    raise ValueError
            except (ValueError,TypeError,OverflowError):
                issues.append('Invalid '+field+': '+trial_id)
        if not row.get('actual_finger') or not row.get('participant_id'):
            issues.append('Missing actual identity: '+trial_id)
        for field in ('total_ms','acquisition_ms','analysis_ms','matching_ms'):
            try:
                number=float(row.get(field))
                if not math.isfinite(number) or number<0:
                    raise ValueError
            except (ValueError,TypeError,OverflowError):
                issues.append('Invalid timing '+field+': '+trial_id)
        errors.extend(issues)
        if not issues:
            valid.append(row)
    return valid,errors


def summarize(rows):
    rows,errors=validated_trials(rows)
    groups={}
    for row in rows:
        key=(row['phase'],row['mode'],row['method'],int(row['level']),row['config'])
        groups.setdefault(key,[]).append(row)
    result=[]
    for key,rs in groups.items():
        matched=[r for r in rs if r['status'] in ('MATCH','NO_MATCH')]
        genuine=[r for r in matched if r['truth']=='GENUINE']
        impostor=[r for r in matched if r['truth']=='IMPOSTOR']
        fa=sum(r['status']=='MATCH' for r in impostor)
        fr=sum(r['status']=='NO_MATCH' for r in genuine)
        scores=[float(r['score']) for r in matched]
        qualities=[float(r['Q']) for r in rs if r['Q'] is not None]
        acq_failed=sum(r['status']=='ACQUISITION_FAILURE' for r in rs)
        result.append({
            'phase':key[0], 'mode':key[1], 'method':key[2], 'level':key[3], 'config':key[4],
            'attempts':len(rs), 'genuine_matched':len(genuine), 'impostor_matched':len(impostor),
            'false_accepts':fa, 'false_rejects':fr,
            'FAR':rate(fa,len(impostor)), 'FRR':rate(fr,len(genuine)),
            'acquisition_failures':acq_failed, 'acquisition_failure_rate':rate(acq_failed,len(rs)),
            'processing_failures':sum(r['status']=='PROCESSING_FAILURE' for r in rs),
            'cancelled':sum(r['status']=='CANCELLED' for r in rs),
            'cancellation_rate':rate(sum(r['status']=='CANCELLED' for r in rs),len(rs)),
            'response_mean_ms':statistics.mean(float(r['total_ms']) for r in rs),
            'response_sd_ms':statistics.stdev(float(r['total_ms']) for r in rs) if len(rs)>1 else None,
            'score_mean':statistics.mean(scores) if scores else None,
            'Q_mean':statistics.mean(qualities) if qualities else None,
            'missing_genuine':max(0,120-sum(r['truth']=='GENUINE' and r['status']!='CANCELLED' for r in rs)),
            'missing_impostor':max(0,120-sum(r['truth']=='IMPOSTOR' and r['status']!='CANCELLED' for r in rs)),
        })
    return result,errors


def compare_methods(groups):
    out=[]
    for b in groups:
        if b['method']!='BASELINE':
            continue
        others=[s for s in groups if s['method']=='SCREENING' and all(s[k]==b[k] for k in ('phase','mode','level','config'))]
        if not others:
            continue
        s=others[0]
        reduction=(b['FRR']-s['FRR'])/b['FRR'] if b['FRR'] and s['FRR'] is not None else None
        out.append({'phase':b['phase'],'mode':b['mode'],'level':b['level'],'config':b['config'],'relative_FRR_reduction':reduction,'FAR_change':s['FAR']-b['FAR'] if s['FAR'] is not None and b['FAR'] is not None else None,'note':'Descriptive only; verify balanced subjects/conditions and repeated-measure limitations'})
    return out


def enrollment_summary(events):
    final=[e for e in events if e['kind']=='ENROLLMENT_FINAL']
    started=sum(e['kind']=='ENROLLMENT_START' for e in events)
    failed=sum(e['status']=='ENROLLMENT_FAILED' for e in final)
    cancelled=sum(e['status']=='ENROLLMENT_CANCELLED' for e in final)
    return {'started':started,'completed_success':sum(e['status']=='ENROLLED' for e in final),'failed':failed,'cancelled':cancelled,'incomplete_or_interrupted':started-len(final),'failure_rate_finalized':rate(failed,len(final)),'failure_or_cancel_rate_finalized':rate(failed+cancelled,len(final))}


def distribution_chart(rows,path):
    im=Image.new('RGB',(1000,500),'white'); d=ImageDraw.Draw(im)
    d.text((35,15),'Observed matching scores and Q (no data means no performance claim)',fill='black')
    for left,field,low,high in ((50,'score',-1,1),(550,'Q',0,100)):
        vals=[]
        for r in rows:
            try:
                value=float(r.get(field))
                if math.isfinite(value) and low<=value<=high:
                    vals.append(value)
            except (ValueError,TypeError,OverflowError):
                continue
        counts=[0]*20
        for v in vals:
            counts[min(19,max(0,int((v-low)/(high-low)*20)))]+=1
        maximum=max(counts+[1])
        d.text((left,55),f'{field}: n={len(vals)}',fill='black')
        d.line((left,400,left+400,400),fill='black',width=2)
        for i,n in enumerate(counts):
            height=280*n/maximum
            d.rectangle((left+i*20,399-height,left+i*20+16,399),fill='#286B79')
        d.text((left,420),str(low),fill='black'); d.text((left+380,420),str(high),fill='black')
    im.save(path)


def export_analysis(db,folder):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    rows=db.query('SELECT * FROM trials ORDER BY timestamp')
    groups,errors=summarize(rows)
    valid_rows,_=validated_trials(rows)
    references=db.query("SELECT t.* FROM templates t JOIN participants p USING(participant_id) WHERE p.phase='evaluation'")
    result={'mode':db.mode,'groups':groups,'comparisons':compare_methods(groups),'enrollment':enrollment_summary(db.query('SELECT * FROM events')),'completeness':study_completeness(valid_rows,db.mode,references),'validation_errors':errors,'records_received':len(rows),'records_analyzed':len(valid_rows),'note':'Invalid/duplicate records are excluded from metrics; raw trials.csv retains them. Empty groups = NOT ESTIMABLE, never FAR=0 or FRR=0. Engineering thresholds are uncalibrated.'}
    (folder/'analysis.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
    db.export('trials',folder/'trials.csv')
    with (folder/'summary.csv').open('w',newline='',encoding='utf-8-sig') as f:
        fields=list(groups[0]) if groups else ['phase','mode','method','level','attempts','FAR','FRR']
        writer=csv.DictWriter(f,fields);writer.writeheader();writer.writerows(groups)
    distribution_chart(valid_rows,folder/'distributions.png')
    curve=calibration_curve(valid_rows)
    with (folder/'pilot_threshold_curve.csv').open('w',newline='',encoding='utf-8-sig') as f:
        fields=['mode','method','config','threshold','genuine_n','impostor_n','FAR','FRR']
        writer=csv.DictWriter(f,fields);writer.writeheader();writer.writerows(curve)
    pilot=[json.loads(e['details']) for e in db.query("SELECT details FROM events WHERE kind='PILOT_QUALITY' AND status='SUCCESS'")]
    (folder/'pilot_quality_progress.json').write_text(json.dumps({'new_database_successes':len(pilot),'original_csv_successes_separate':1,'target':100,'records':pilot},indent=2),encoding='utf-8')
    return result


def calibration_curve(rows):
    """Threshold sweep uses PILOT scores only. Does not select an alleged optimum.

    Export is descriptive: low counts and repeated subjects limit confidence.
    The operator must retain the protocol and freeze a justified choice BEFORE evaluation.
    """
    out=[]
    pilot=[]
    for row in rows:
        if row.get('phase')!='pilot' or row.get('status') not in ('MATCH','NO_MATCH'):
            continue
        try:
            score=float(row.get('score'))
            if math.isfinite(score) and -1<=score<=1:
                pilot.append({**row,'score':score})
        except (ValueError,TypeError,OverflowError):
            continue
    # Q/enrollment or matcher configuration changes must not be pooled together.
    keys=sorted({(r['mode'],r['method'],r.get('config','')) for r in pilot})
    for mode,method,config in keys:
        rs=[r for r in pilot if (r['mode'],r['method'],r.get('config',''))==(mode,method,config)]
        genuine=[r['score'] for r in rs if r['truth']=='GENUINE']
        impostor=[r['score'] for r in rs if r['truth']=='IMPOSTOR']
        if not genuine or not impostor:
            continue
        for i in range(-100,101):
            threshold=i/100
            out.append({'mode':mode,'method':method,'config':config,'threshold':threshold,'genuine_n':len(genuine),'impostor_n':len(impostor),'FAR':rate(sum(s>=threshold for s in impostor),len(impostor)),'FRR':rate(sum(s<threshold for s in genuine),len(genuine))})
    return out


def study_completeness(rows,mode,references=None):
    """Count missing planned evaluation attempts and placement imbalance."""
    started=[r for r in rows if r['phase']=='evaluation' and r['mode']==mode]
    evaluation=[r for r in started if r['status']!='CANCELLED']
    configurations=[]
    for method in ('BASELINE','SCREENING'):
        for level in (1,3,5):
            group=[r for r in evaluation if r['method']==method and int(r['level'])==level]
            counts={truth:sum(r['truth']==truth for r in group) for truth in ('GENUINE','IMPOSTOR')}
            missing={truth:max(0,120-n) for truth,n in counts.items()}
            conditions={truth:{condition:sum(r['truth']==truth and r['condition']==condition for r in group) for condition in ('NORMAL','OFFSET','PARTIAL')} for truth in counts}
            configurations.append({'method':method,'level':level,'counts':counts,'missing':missing,'placement_counts':conditions,'placement_targets_per_truth':{'NORMAL':72,'OFFSET':30,'PARTIAL':18}})
    participants=len({r['participant_id'] for r in evaluation})
    fingers=len({(r['participant_id'],r['actual_finger']) for r in evaluation})
    protocols=sorted({r.get('config','') for r in evaluation})
    result={'evaluation_attempts':len(evaluation),'cancelled_evaluation_attempts':len(started)-len(evaluation),'target_attempts':1440,'actual_participants':participants,'target_participants':12,'missing_participants':max(0,12-participants),'actual_fingers':fingers,'target_fingers':24,'missing_fingers':max(0,24-fingers),'protocol_configs':protocols,'mixed_protocol_configs':len(protocols)>1,'configurations':configurations}
    if references is not None:
        unique={(r['student_id'],r['method']) for r in references}
        reference_fingers={(r['participant_id'],r['finger']) for r in references}
        paired={sid for sid,method in unique if (sid,'BASELINE') in unique and (sid,'SCREENING') in unique}
        result['references']={'enrolled_references':len(unique),'target_references':48,
                              'missing_references':max(0,48-len(unique)),
                              'distinct_fingers':len(reference_fingers),'target_fingers':24,
                              'paired_claimed_ids':len(paired),'target_paired_claimed_ids':24}
    return result


def trial_plan(path,seed=14):
    """Scheduling only: 1,440 EMPTY outcome slots, never fake measurements."""
    rows=[]
    for method in ('BASELINE','SCREENING'):
        for level in (1,3,5):
            for truth in ('GENUINE','IMPOSTOR'):
                for i in range(120):
                    condition='NORMAL' if i<72 else 'OFFSET' if i<102 else 'PARTIAL'
                    rows.append(dict(method=method,level=level,truth=truth,condition=condition,outcome='NOT_COLLECTED'))
    random.Random(seed).shuffle(rows)
    with Path(path).open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,['method','level','truth','condition','outcome']);w.writeheader();w.writerows(rows)
