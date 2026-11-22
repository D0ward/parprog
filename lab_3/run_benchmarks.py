#!/usr/bin/env python3
"""Run real measurements; requires only Python's standard library and g++."""
import csv, json, os, platform, random, shutil, subprocess, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
os.environ["LC_ALL"] = "C"
DATA = ROOT / 'data'
DATA.mkdir(exist_ok=True)
(DATA/'COMPLETE').unlink(missing_ok=True)
REPEATS = int(os.environ.get('LAB3_REPEATS', '5'))
if REPEATS < 3: raise SystemExit('At least 3 repeats required')
env = os.environ.copy()
env.update(OMP_DYNAMIC='FALSE', OMP_PROC_BIND='close', OMP_PLACES='cores', OMP_WAIT_POLICY='PASSIVE')
def capture(args):
    return subprocess.check_output(args, text=True, stderr=subprocess.STDOUT).strip()
flags = ['-std=c++17', '-O3', '-march=native', '-fopenmp', '-Wall', '-Wextra', '-Wpedantic']
for name in ['lab3_time', 'lab3_parallel']:
    subprocess.run(['g++', *flags, name+'.cpp', '-o', str(ROOT/name)], check=True)
metadata = {'date':time.strftime('%Y-%m-%d %H:%M:%S %z'), 'platform':platform.platform(),
 'cpu':capture(['lscpu']), 'os_release':Path('/etc/os-release').read_text(),
 'meminfo':Path('/proc/meminfo').read_text(), 'compiler':capture(['g++','--version']),
 'flags':flags, 'repeats':REPEATS,
 'environment':{k:env[k] for k in ['OMP_DYNAMIC','OMP_PROC_BIND','OMP_PLACES','OMP_WAIT_POLICY']}}
metadata['openmp'] = subprocess.run(['g++','-fopenmp','-dM','-E','-x','c++','-'],input='',text=True,capture_output=True,check=True).stdout
metadata['openmp'] = '\n'.join(x for x in metadata['openmp'].splitlines() if '_OPENMP' in x)
(DATA/'environment.json').write_text(json.dumps(metadata,ensure_ascii=False,indent=2))
# Make the user's plotting scripts available for adaptation in the shared folder.
old=Path('/home/doward/parprog/lab2')
if old.is_dir():
    dest=ROOT/'lab2_plot_references';dest.mkdir(exist_ok=True)
    for f in old.glob('*.py'): shutil.copy2(f,dest/f.name)
# A separate process is used for each observation. Initialization is outside timing.
# Warm-up observations are verified but excluded from raw.csv.
def solve(mode,n,p,seed):
    exe='lab3_time' if mode=='seq' else 'lab3_parallel'
    text=capture_env([str(ROOT/exe),str(n),str(p),str(seed)])
    row=next(csv.reader([text]))
    if len(row)!=8 or row[-1]!='OK': raise RuntimeError(text)
    if int(row[1])!=p: raise RuntimeError('Wrong team size')
    return row
def capture_env(args):
    return subprocess.check_output(args,env=env,text=True,stderr=subprocess.STDOUT).strip()
print('Checking small systems and warming up...',flush=True)
for n in [1,2,17]:
    for p in [1,2,6,12,16]: solve('par',n,p,920215)
    solve('seq',n,1,920215)
solve('seq',3000,1,920214)
for p in range(1,17): solve('par',3000,p,920214)
fields=['experiment','mode','repeat','N','threads','seed','forward_s','back_s','total_s','max_error','status']
count=0
total=REPEATS*(6+17)
with (DATA/'raw.csv').open('w',newline='') as f:
    writer=csv.writer(f);writer.writerow(fields)
    for rep in range(REPEATS):
        jobs=[('size','seq',n,1) for n in [500,1000,1500,2000,2500,3000]]
        jobs += [('scaling','seq',3000,1)] + [('scaling','par',3000,p) for p in range(1,17)]
        random.Random(920215+rep).shuffle(jobs)
        for experiment,mode,n,p in jobs:
            row=solve(mode,n,p,920215+rep)
            writer.writerow([experiment,mode,rep+1,*row]);f.flush()
            count+=1
            print(f'[{count}/{total}] {experiment} {mode} N={n} P={p}: {float(row[5]):.6f} s; error={row[6]}',flush=True)
(DATA/'COMPLETE').write_text(f'{count} verified observations\n')
print('DONE. Results saved in '+str(DATA),flush=True)
