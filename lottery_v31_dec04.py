"""Reproducible V3.1 run 2026-12-04; same V3.0-family sampler and scoring functions as saved 2026-11-06 source.
Official draw pages attempted; independent published results 1252 and 344 were cross-checked.
Unavailable long-window baselines are explicitly archived, not treated as freshly recomputed.
"""
from pathlib import Path
import re, json, random, math, itertools, statistics, collections
ROOT=Path('/mnt/data')
ARCH=ROOT/'lottery_archive'
PRIOR=json.loads((ROOT/'lottery_v31_nov27_result.json').read_text())
NOV20=json.loads((ROOT/'lottery_v31_nov20_result.json').read_text())
NOV13=json.loads((ROOT/'lottery_v31_nov13_result.json').read_text())
NOV06=json.loads((ROOT/'lottery_v31_nov06_result.json').read_text())
OCT16=json.loads((ARCH/'lottery_sources/lottery_v31_oct16_result.json').read_text())
OCT23=json.loads((ARCH/'lottery_sources/lottery_v31_oct23_result.json').read_text())
OCT30=json.loads((ARCH/'lottery_v31_oct30_result.json').read_text())
SRC=(ARCH/'lottery_sources/lottery_v31_oct16.py').read_text()
DATE='2026-12-04';SEED=20261204;rnd=random.Random(SEED)
lotto_txt=re.search(r"lotto_txt='{3}(.*?)'{3}",SRC,re.S).group(1)
lotto={int(row.split(':')[0]):tuple(sorted(map(int,row.split(':')[1].split()))) for row in lotto_txt.strip().splitlines()}
lotto.update({1246:(16,22,23,24,27,28),1247:(8,14,21,22,42,45),1248:(16,18,27,36,38,42),1249:(2,11,16,25,34,35),1250:(1,5,18,23,27,28),1251:(14,18,19,29,40,45),1252:(9,19,23,28,33,44)})
pension_txt=re.search(r"pension_txt='{3}(.*?)'{3}",SRC,re.S).group(1)
pension={int(r):(int(g),s) for r,g,s in (line.split() for line in pension_txt.strip().splitlines())}
pension.update({338:(1,'354154'),339:(3,'136515'),340:(4,'194892'),341:(3,'194929'),342:(4,'051131'),343:(1,'574169'),344:(2,'980317')})
assert len(lotto)==48 and sorted(lotto)==list(range(1205,1253))
assert len(pension)==107 and sorted(pension)==list(range(238,345))
assert all(len(set(v))==6 and all(1<=x<=45 for x in v) for v in lotto.values())
assert all(1<=g<=5 and len(s)==6 and s.isdigit() for g,s in pension.values())
bonus_l=43;bonus_p='023986'
win=set(lotto[1252]);wg,ws=pension[344]
weights_l=dict(PRIOR['weights_lotto']);weights_p=dict(PRIOR['weights_pension'])
assert round(sum(weights_l.values()),8)==100 and round(sum(weights_p.values()),8)==100
assert all(10<=v<=25 for v in list(weights_l.values())+list(weights_p.values()))
models_l=['균형','미출현','상승','무작위','동반','혼합']
models_p=['조별','자리별','추세','무작위','혼합']
old_picks_l=PRIOR['lotto_recommendations'];old_picks_p=PRIOR['pension_recommendations']
last_l=[]
for i,r in enumerate(old_picks_l,1):
    matched=sorted(set(r['numbers']) & win);n=len(matched)
    prize={3:5000,4:50000}.get(n,0)
    last_l.append(dict(rank=i,model=r['model'],numbers=r['numbers'],hit=n,matched=matched,payout=prize))
last_p=[]
for i,r in enumerate(old_picks_p,1):
    g,s=r['group'],r['six'];suff=0
    for a,b in zip(s[::-1],ws[::-1]):
        if a!=b:break
        suff+=1
    payout={0:0,1:1000,2:5000,3:50000,4:100000,5:1000000}.get(suff,0)
    if suff==6 or s==bonus_p:raise RuntimeError('Unimplemented high prize for this draw, verify separately')
    last_p.append(dict(rank=i,model=r['model'],group=g,number=s,group_hit=g==wg,suffix=suff,front5=sum(a==b for a,b in zip(s[:5],ws[:5])),payout=payout))
assert len(last_l)==10 and len(last_p)==10
assert sum(r['payout'] for r in last_l)==0
assert sum(r['payout'] for r in last_p)==1000
assert sum(r['suffix']>=2 for r in last_p)==0

# Four-week review of archived per-game records, with current draw included.
review_l={};review_p={}
for m in models_l:
    rows=[r for source in (NOV13,NOV20,PRIOR) for r in source['last_week_lotto'] if r['model']==m]+[r for r in last_l if r['model']==m]
    review_l[m]={'n':len(rows),'mean':statistics.mean(r['hit'] for r in rows),'ge3':sum(r['hit']>=3 for r in rows),'ge3_pct':100*sum(r['hit']>=3 for r in rows)/len(rows)}
for m in models_p:
    rows=[r for source in (NOV13,NOV20,PRIOR) for r in source['last_week_pension'] if r['model']==m]+[r for r in last_p if r['model']==m]
    review_p[m]={'n':len(rows),'front5_mean':statistics.mean(r['front5'] for r in rows),'ge2':sum(r['suffix']>=2 for r in rows),'ge2_pct':100*sum(r['suffix']>=2 for r in rows)/len(rows)}
# No weight adjustment because four-week samples contain only 4-8 observations per model.

# Actual OOS is separate from historical roll-forward simulation.
oos={m:dict(PRIOR['oos_actual_lotto'][m]) for m in models_l}
for r in last_l:
    v=oos[r['model']]
    v['sum_hits']=v.get('sum_hits',round(v['games']*v['mean']))+r['hit']
    v['games']+=1
    v['mean']=round(v['sum_hits']/v['games'],4)
    v['hit3']+=int(r['hit']>=3)
    v['hit4']+=int(r['hit']>=4)
    v['max']=max(v['max'],r['hit'])
    v['prize']+=r['payout']
for m,v in oos.items():
    v['rate3']=round(100*v['hit3']/v['games'],2)
    v['rate4']=round(100*v['hit4']/v['games'],2)
    v['vs_random_mean']=round(v['mean']-.8,4)
assert sum(v['games'] for v in oos.values())==170
assert sum(v['prize'] for v in oos.values())==30000

numc={n:collections.Counter(itertools.chain.from_iterable(lotto[j] for j in range(1253-n,1253))) for n in (10,20,40)}
last_seen={n:next((1252-j for j in range(1252,1204,-1) if n in lotto[j]),45) for n in range(1,46)}
full_gp={1:69,2:59,3:71,4:80,5:65};assert sum(full_gp.values())==344
posfreq={n:[collections.Counter(pension[t][1][j] for t in range(345-n,345)) for j in range(6)] for n in (10,30,50,100)}


def nc(n):return len(set(4 if x>=37 else (x-1)//9 for x in n))

def struct_score(n):
    odd=sum(x%2 for x in n);low=sum(x<=22 for x in n)
    return max(0,100-8*abs(odd-3)-8*abs(low-3)-0.4*abs(sum(n)-138)+5*(nc(n)-4))

def weighted_sample(dist,rng,k=6):
    remain=list(dist);out=[]
    for _ in range(k):
        weights=[max(1e-8,dist[z]) for z in remain]
        x=rng.choices(remain,weights=weights,k=1)[0];remain.remove(x);out.append(x)
    return tuple(sorted(out))

def l_context(end):
    def use(n):return [lotto[j] for j in range(max(1205,end-n),end)]
    a=use(40);b=use(20);c=use(10)
    c40=collections.Counter(itertools.chain.from_iterable(a));c20=collections.Counter(itertools.chain.from_iterable(b));c10=collections.Counter(itertools.chain.from_iterable(c))
    gaps={n:next((end-1-j for j in range(end-1,1204,-1) if n in lotto[j]),end-1205) for n in range(1,46)}
    pairs=collections.Counter(p for draw in a for p in itertools.combinations(sorted(draw),2))
    return c10,c20,c40,gaps,pairs

def dist_mod(model,ctx):
    c10,c20,c40,gaps,pairs=ctx
    if model=='균형':return {n:1+.03*c40[n]+.06*c20[n] for n in range(1,46)}
    if model=='미출현':return {n:(1+gaps[n]/8)**1.5 for n in range(1,46)}
    if model=='상승':return {n:(.5+.2*c10[n]+.07*c20[n])**1.3 for n in range(1,46)}
    if model=='동반':return {n:1+.075*sum(q for (a,b),q in pairs.items() if (a==n or b==n) and q>=3) for n in range(1,46)}
    if model=='혼합':return {n:1+.08*c20[n]+.015*gaps[n]+.04*c40[n] for n in range(1,46)}
    return {n:1 for n in range(1,46)}

def pred_mod(model,combo,ctx):
    c10,c20,c40,gaps,pairs=ctx
    if model=='무작위':return 50.0
    if model=='균형':return .58*struct_score(combo)+.42*(35+65*sum(c40[x] for x in combo)/(6*11))
    if model=='미출현':return 30+70*sum(min(30,gaps[x]) for x in combo)/(6*30)
    if model=='상승':return 30+70*sum(c10[x]*.6+c20[x]*.4 for x in combo)/(6*8)
    if model=='동반':return 28+72*sum(pairs[p] for p in itertools.combinations(combo,2))/(15*6)
    return .55*struct_score(combo)+.45*(35+65*sum(c20[x]*.6+c40[x]*.4 for x in combo)/(6*8))

def port_mod(combo,selected):
    if not selected:return 100.
    avg=sum(len(set(combo)&set(old)) for _,old in selected)/len(selected)
    div=len(set(itertools.chain.from_iterable(old for _,old in selected))|set(combo))
    return max(0,min(100,100-16*avg+2*(div-6)/10))

def lotto_portfolio(end,seed,tries=900):
    rng=random.Random(seed);ctx=l_context(end)
    models=['균형','균형','미출현','미출현','상승','동반','혼합','혼합','무작위','무작위']
    chosen=[]
    for model in models:
        if model=='무작위':
            cc=tuple(sorted(rng.sample(range(1,46),6)))
            while cc in [x for _,x in chosen]:cc=tuple(sorted(rng.sample(range(1,46),6)))
            chosen.append((model,cc));continue
        opts=[]
        freq=collections.Counter(itertools.chain.from_iterable(x for _,x in chosen))
        dist=dist_mod(model,ctx)
        for _ in range(tries):
            cc=weighted_sample(dist,rng)
            if any(len(set(cc)&set(x))>2 for _,x in chosen):continue
            if any(freq[n]>=3 for n in cc):continue
            ps=pred_mod(model,cc,ctx);po=port_mod(cc,chosen)
            bonus=(weights_l[model]/(100/6)-1)*1.5
            opts.append((round(.6*ps+.4*po+bonus,5),cc))
        if not opts:
            # progressive feasibility fallback, preserve model sampling distribution
            for _ in range(25000):
                cc=weighted_sample(dist,rng)
                if all(len(set(cc)&set(x))<=2 for _,x in chosen) and all(freq[n]<3 for n in cc):break
            else:raise ValueError('Insufficient admissible candidate sampling')
        else: cc=max(opts)[1]
        chosen.append((model,cc))
    return chosen,ctx


l_choices,lc=lotto_portfolio(1253,SEED,2200)
l_recs=[]
for model,cc in l_choices:
    pr=round(pred_mod(model,cc,lc),1)
    po=round(port_mod(cc,[(m,v) for m,v in l_choices if cc!=v]),1)
    adj=(weights_l[model]/(100/6)-1)*1.5
    final=round(.6*pr+.4*po+adj,1)
    odd=sum(n%2 for n in cc);low=sum(n<=22 for n in cc)
    l_recs.append(dict(model=model,numbers=cc,odd_even=f'{odd}:{6-odd}',low_high=f'{low}:{6-low}',sum=sum(cc),consecutive=sum(b-a==1 for a,b in zip(cc,cc[1:])),ranges=nc(cc),prev_overlap=len(set(cc)&win),prediction=pr,portfolio=po,weighted=final))
l_recs.sort(key=lambda x:(-x['weighted'],x['numbers']))
l_freq=collections.Counter(x for _,c in l_choices for x in c)
l_check={'unique_combinations':len({c for _,c in l_choices}),'unique_numbers':len(l_freq),'max_number_repeats':max(l_freq.values()),'numbers_over_3':{n:c for n,c in l_freq.items() if c>3},'max_pair_overlap':max(len(set(a)&set(b)) for (_,a),(_,b) in itertools.combinations(l_choices,2))}
assert len(l_recs)==10 and l_check['unique_combinations']==10 and l_check['unique_numbers']>=30
# Last-20 sequential testing with same generation functions, not a claim of future predictive efficacy.
forward={m:[] for m in models_l}
for t in range(1233,1253):
    chosen,_=lotto_portfolio(t,135790+t*113,tries=180)
    for model,c in chosen:forward[model].append(len(set(c)&set(lotto[t])))
l_bt20={m:{'games':len(arr),'mean':round(statistics.mean(arr),3),'ge3_pct':round(100*sum(x>=3 for x in arr)/len(arr),2),'ge4_pct':round(100*sum(x>=4 for x in arr)/len(arr),2),'max':max(arr)} for m,arr in forward.items()}
# Four distinct historical sets: pension targets 341,342,343,344.
recent4={r['six'] for source in (NOV06,NOV13,NOV20,PRIOR) for r in source['pension_recommendations']}
assert len(recent4)==40, f'recent4 had {len(recent4)} entries'
model_g=['조별','자리별','추세','무작위','혼합']*2
groupassign=[1,2,3,4,5,5,1,2,3,4]
endings=list(range(10));rnd.shuffle(endings)


def posfit(s,n):return sum(posfreq[n][i][c] for i,c in enumerate(s))/(6*n/10)

def rep(s):return len(s)-len(set(s))

def p_pred(model,g,s):
    recent=posfit(s,10);mid=posfit(s,50);long=posfit(s,100)
    if model=='무작위':return 50.0
    if model=='조별':return max(0,min(100,50+30*(full_gp[g]/(344/5)-1)+8*(long-1)))
    if model=='자리별':return max(0,min(100,55+25*(long-1)+10*(mid-1)))
    if model=='추세':return max(0,min(100,55+18*(recent-1)+14*(mid-1)))
    return max(0,min(100,55+12*(recent-1)+14*(mid-1)+10*(long-1)))

def p_port(s,prev):
    if not prev:return max(0,100-5*rep(s))
    most=max(sum(a==b for a,b in zip(s[:5],v[:5])) for v in prev)
    return max(0,100-13*max(0,most-1)-5*rep(s))

def pgen_raw(model,g,end,prior,rng):
    if model=='무작위':return ''.join(str(rng.randrange(10)) for _ in range(5))+str(end)
    result=[]
    for k in range(5):
        ww=[]
        for d in '0123456789':
            if model=='조별':w=1+posfreq[100][k][d]
            elif model=='자리별':w=1+2*posfreq[100][k][d]
            elif model=='추세':w=1+4*posfreq[10][k][d]+posfreq[30][k][d]
            else:w=1+2*posfreq[10][k][d]+posfreq[50][k][d]+posfreq[100][k][d]/3
            ww.append(w)
        result.append(rng.choices(list('0123456789'),weights=ww)[0])
    return ''.join(result)+str(end)


p_recs=[];picked=[]
for model,g,end in zip(model_g,groupassign,endings):
    candidates=[]
    for _ in range(3000):
        s=pgen_raw(model,g,end,picked,rnd)
        if s in recent4 or s in picked:continue
        if model!='무작위' and any(sum(a==b for a,b in zip(s[:5],prev[:5]))>2 for prev in picked):continue
        if s[-2:] in [v[-2:] for v in picked]:continue
        pr=p_pred(model,g,s);po=p_port(s,picked)
        candidates.append((.6*pr+.4*po,s,pr,po))
        if model=='무작위':break
    if not candidates:raise ValueError('Candidate shortage for pension')
    _,s,pr,po=max(candidates)
    picked.append(s)
    trend=[int(round(sum(100*posfreq[per][i][d]/max(posfreq[per][i].values()) for i,d in enumerate(s))/6)) for per in (10,30,50)]
    p_recs.append(dict(model=model,group=g,six=s,group_frequency=full_gp[g],position_frequency100=[posfreq[100][i][c] for i,c in enumerate(s)],recent_trends=trend,repetitions=rep(s),digit_sum=sum(map(int,s)),last_position_matches=sum(a==b for a,b in zip(s,ws)),prediction=round(pr,1),portfolio=round(po,1),weighted=round(.6*pr+.4*po+(weights_p[model]/20-1)*1.5,1)))
p_recs.sort(key=lambda x:(-x['weighted'],x['group'],x['six']))
p_check={'groups':dict(collections.Counter(x['group'] for x in p_recs)),'endings':sorted(int(x['six'][-1]) for x in p_recs),'unique_full6':len({x['six'] for x in p_recs}),'unique_last2':len({x['six'][-2:] for x in p_recs}),'recent4_repeat':len(recent4 & {x['six'] for x in p_recs})}
assert len(p_recs)==10 and set(p_check['groups'].values())=={2}
assert p_check['endings']==list(range(10)) and p_check['unique_full6']==10 and p_check['unique_last2']==10 and p_check['recent4_repeat']==0


def p_train_candidate(model,train,rng):
    counts=collections.Counter(pension[t][0] for t in train)
    if model=='조별':g=max(range(1,6),key=lambda x:(counts[x],-x))
    elif model=='무작위':g=rng.randint(1,5)
    else:g=rng.choices(range(1,6),weights=[1+counts[x] for x in range(1,6)])[0]
    winfre={n:[collections.Counter(pension[t][1][i] for t in train[-min(n,len(train)):]) for i in range(6)] for n in (10,30,50,100)}
    s=[]
    for i in range(6):
        if model=='무작위':s.append(str(rng.randrange(10)));continue
        weights=[]
        for ch in '0123456789':
            if model=='조별':w=1+winfre[100][i][ch]
            elif model=='자리별':w=1+2*winfre[100][i][ch]
            elif model=='추세':w=1+4*winfre[10][i][ch]+winfre[30][i][ch]
            else:w=1+2*winfre[10][i][ch]+winfre[50][i][ch]+winfre[100][i][ch]/3
            weights.append(w)
        s.append(rng.choices(list('0123456789'),weights=weights)[0])
    return g,''.join(s)


pback={}
for window,warm in [(50,10),(100,20)]:
    rows={m:[] for m in weights_p}
    lower=345-window
    for t in range(lower+warm,345):
        train=list(range(lower,t))
        for ix,model in enumerate(weights_p):
            g,s=p_train_candidate(model,train,random.Random(SEED+3791*t+117*ix))
            wg2,ws2=pension[t]
            suffix=0
            for a,b in zip(s[::-1],ws2[::-1]):
                if a!=b:break
                suffix+=1
            rows[model].append(dict(group=int(g==wg2),suffix=suffix,front5=sum(a==b for a,b in zip(s[:5],ws2[:5])),allpos=sum(a==b for a,b in zip(s,ws2))))
    pback[str(window)]={}
    for model,rr in rows.items():
        n=len(rr);ss=[r['suffix'] for r in rr]
        pback[str(window)][model]={'evaluated':n,'group_pct':round(100*sum(r['group'] for r in rr)/n,2),'suffix_pct':[round(100*sum(s>=k for s in ss)/n,2) for k in range(1,7)],'front5_mean':round(statistics.mean(r['front5'] for r in rr),3),'position_mean':round(statistics.mean(r['allpos'] for r in rr),3),'last20':{'suffix_ge2_pct':round(5*sum(s>=2 for s in ss[-20:]),2),'front5_mean':round(statistics.mean(r['front5'] for r in rr[-20:]),3)}}
# Update inherited V3.1 7-week OOS for pension with this week, not full 17-week performance.
pension_oos_8weeks={}
for model in models_p:
    prior=PRIOR['pension_oos_7week_verified'][model]
    new=[r for r in last_p if r['model']==model]
    assert len(new)==2
    count=prior['tickets']+len(new)
    pension_oos_8weeks[model]={'tickets':count,'suffix_2_plus':prior['suffix_2_plus']+sum(r['suffix']>=2 for r in new),'suffix_3_plus':prior['suffix_3_plus']+sum(r['suffix']>=3 for r in new),'front5_mean':round((prior['front5_mean']*prior['tickets']+sum(r['front5'] for r in new))/count,3),'payout_portfolio_only':prior['payout_portfolio_only']+sum(r['payout'] for r in new)}
recs={'data_date':DATE,'last_draws':{'lotto':{'round':1252,'date':'2026-11-28','numbers':list(lotto[1252]),'bonus':bonus_l},'pension':{'round':344,'date':'2026-12-03','group':wg,'six':ws,'bonus':bonus_p}},'next_rounds':{'lotto':1253,'pension':345,'lotto_date':'2026-12-05','pension_date':'2026-12-10'},'weights_lotto':weights_l,'weights_pension':weights_p,'weights_status':'Reviewed Dec 04; weights unchanged due to small sample; next review 2027-01-01','data_limits':{'lotto_local_draws':'1205..1252 (48 consecutive rounds); 100/300/whole archived only','pension_local_draws':'238..344 (107 consecutive rounds); whole 1..344 archived only','pension_full_groups':'anchored previous 343 group totals + group 2 for round 344'},'last_week_lotto':last_l,'last_week_pension':last_p,'last_week_summary':{'lotto_hits_sum':sum(r['hit'] for r in last_l),'lotto_mean':round(statistics.mean(r['hit'] for r in last_l),3),'lotto_prize':sum(r['payout'] for r in last_l),'pension_suffix2plus':sum(r['suffix']>=2 for r in last_p),'pension_front5_mean':round(statistics.mean(r['front5'] for r in last_p),3),'pension_prize':sum(r['payout'] for r in last_p)},'oos_actual_lotto':oos,'oos_forward_sim_last20':l_bt20,'baseline_lotto_archived_unverified':PRIOR['baseline_lotto_archived_unverified'],'pension_simulated_backtest':pback,'pension_baseline_archived_unverified':PRIOR['pension_baseline_archived_unverified'],'pension_oos_8week_verified':pension_oos_8weeks,'lotto_recommendations':l_recs,'pension_recommendations':p_recs,'checks':{'lotto':l_check,'pension':p_check},'lotto_frequency':{str(k):numc[k].most_common(12) for k in (10,20,40)},'lotto_absence':sorted(last_seen.items(),key=lambda z:-z[1])[:12],'pension_groups':full_gp,'pension_recent_groups':{str(n):dict(collections.Counter(pension[t][0] for t in range(345-n,345))) for n in (10,30,50)},'pension_recent_topdigit':{str(n):{str(i):posfreq[n][i].most_common(3) for i in range(6)} for n in (10,30,50,100)},'cumulative_17weeks':{'cost_lotto':170000,'cost_pension':170000,'payout_lotto':PRIOR['cumulative_16weeks']['payout_lotto']+sum(r['payout'] for r in last_l),'payout_pension':PRIOR['cumulative_16weeks']['payout_pension']+sum(r['payout'] for r in last_p)},'retrieval_provenance':{'official':'Both official result pages inaccessible; independent published results cross-checked','lotto_crosscheck':'2026-11-28 round1252 9 19 23 28 33 44 bonus43 from Yonhap and Todaylotto','pension_crosscheck':'2026-12-03 round344 2조980317 bonus023986 from Econovill and Notice Lotto','scripts':'new generator reuses exact V3.0-family model functions from previous run; full old source retained in archive'},'eval_warning':'Prior OOS 16-week aggregate is inherited from saved record; exact all-round original source not fully reverified. Simulated 20/50/100 tests are fresh local-history experiments and NOT the inaccessible full V3.0 historical execution.'}
assert sum(v['prize'] for v in oos.values())==recs['cumulative_17weeks']['payout_lotto']
assert sum(v['games'] for v in oos.values())==170
assert all(len(set(a)&set(b))<=2 for (ma,a),(mb,b) in itertools.combinations(l_choices,2) if ma!='무작위' and mb!='무작위')
recs['four_week_review']={'lotto':review_l,'pension':review_p,'decision':'retain all weights; small samples, no reliable difference'}
recs['checks']['pension']['max_pair_position_overlap']=max(sum(x==y for x,y in zip(a['six'],b['six'])) for a,b in itertools.combinations(p_recs,2))
recs['checks']['lotto']['overlap_exceptions']=[(i+1,j+1,sorted(set(a['numbers'])&set(b['numbers']))) for (i,a),(j,b) in itertools.combinations(enumerate(l_recs),2) if len(set(a['numbers'])&set(b['numbers']))>2]
recs['raw_draws_lotto']={str(k):list(v) for k,v in sorted(lotto.items())}
recs['raw_draws_pension']={str(k):{'group':v[0],'six':v[1]} for k,v in sorted(pension.items())}
recs['source_urls']=['https://www.dhlottery.co.kr/lt645/result','https://www.dhlottery.co.kr/pt720/result','https://www.yna.co.kr/view/AKR20261128051800002','https://todaylotto.kr/draws','https://www.econovill.com/news/articleView.html?idxno=759524','https://www.noticedev.com/lotto720/rounds/list/?dateEnd=2026-12-03&dateStart=2020-05-07&page=1']
recs['scoring_limit']='Original preserved sampler scores do not directly include backtest as a scoring term. Weight adjustment is additive in final score. Portfolio score is not a probability. Pension candidate score is calculated at selection time.'
recs['simulation_limit']='Lotto recent20 uses 180 candidate attempts vs 2200 for published candidates; pension standalone sampling uses a weekly seed and does not reproduce a full 10-ticket portfolio.'
out=ROOT/'lottery_v31_dec04_result.json' 
out.write_text(json.dumps(recs,ensure_ascii=False,indent=2))
print('Last draw:',recs['last_draws'])
print('Last week:',recs['last_week_summary'])
print('Lot checks:',l_check)
print('Pension checks:',p_check)
print('Cumulative',recs['cumulative_17weeks'])
print('OOS',json.dumps(oos,ensure_ascii=False))
print('Pension OOS',json.dumps(pension_oos_8weeks,ensure_ascii=False))
for i,r in enumerate(l_recs,1):print('LOTTO',i,r)
for i,r in enumerate(p_recs,1):print('PENSION',i,r)
print('PBT',json.dumps(pback,ensure_ascii=False))
print('LBT',json.dumps(l_bt20,ensure_ascii=False))
