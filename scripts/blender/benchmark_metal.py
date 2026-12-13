"""Benchmark Cycles CPU and Metal on a Mac with matched scenes and settings."""
import argparse
import json
from pathlib import Path
import platform
import re
from statistics import median
import subprocess
from time import perf_counter


def metric(text, name):
    matches = re.findall(r'^\s*(\d+)\s+'+name+r'\s*$',text,flags=re.MULTILINE)
    return int(matches[-1]) if matches else None


def run(blender, prepared, directory, case, shots):
    device,policy = case
    directory.mkdir(parents=True,exist_ok=True)
    log = directory/'cycles.log'
    command = [
        '/usr/bin/time','-l',str(blender),'-b','--factory-startup','--python-exit-code','1',
        '--python',str(Path(__file__).with_name('render_cycles.py')),'--',str(prepared),str(directory),
        '--device',device,'--metalrt',policy,'--preset','weathered','--cycles-print-stats',
    ]
    for shot in shots:
        command.extend(('--shot',shot))
    start = perf_counter()
    with log.open('w') as stream:
        status = subprocess.run(command,stdout=stream,stderr=subprocess.STDOUT,check=False)
    if status.returncode:
        raise RuntimeError(f'Blender benchmark returned {status.returncode}. See {log}')
    report = json.loads((directory/'render-audit.json').read_text())
    if device=='metal':
        assert any(item['type']=='METAL' for item in report['devices'])
    text = log.read_text()
    report.update(process_wall_s=perf_counter()-start,
                  process_max_resident_bytes=metric(text,'maximum resident set size'),
                  process_peak_footprint_bytes=metric(text,'peak memory footprint'),
                  memory_and_device_log_excerpt=[line for line in text.splitlines()
                                                 if re.search(r'(Maximum memory|Peak memory used|MetalRT|CYCLES DEVICES)',
                                                              line,re.IGNORECASE)][:26])
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('blender',type=Path)
    parser.add_argument('prepared_scene',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    if platform.system()!='Darwin':
        parser.error('The memory accounting in this benchmark uses macOS time -l')
    scenarios = [[('metal','ON'),('cpu','AUTO')],[('cpu','AUTO'),('metal','ON')]]
    shots = ('elevation','mahanasi')
    trials = []
    for index,cases in enumerate(scenarios,start=1):
        for device,policy in cases:
            print('Benchmark',index,device,policy,flush=True)
            row=run(args.blender,args.prepared_scene,args.output/f'pair-{index}-{device}',(device,policy),shots)
            trials.append({'pair':index,**row})
    timings = {}
    for device in ('cpu','metal'):
        subset = [row for row in trials if row['device']==device]
        timings[device] = {
            'median_elapsed_s_by_shot':{shot:median(frame['elapsed_s'] for row in subset for frame in row['render']
                                                         if frame['shot']==shot) for shot in shots},
            'process_peak_rss_bytes':max(row['process_max_resident_bytes'] for row in subset),
            'process_peak_footprint_bytes':max(row['process_peak_footprint_bytes'] for row in subset),
        }
    report = {'platform':platform.platform(),'timings':timings,'trials':trials}
    (args.output/'benchmark.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main()
