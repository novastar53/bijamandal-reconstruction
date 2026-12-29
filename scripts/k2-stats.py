"""Aggregate distances from the bidirectional surface checks. No rendering required."""
from pathlib import Path
import json,sys,numpy as np
folder=Path(sys.argv[1])
raw=np.fromfile(folder/'metrics.bin','d').reshape(-1,4)
log=np.loadtxt(folder/'measure.log')
assert np.all(np.isfinite(raw)) and np.all(raw[:,3]>=0)
assert len(raw)==int(log[:,3].sum()) and log[:,5].sum()==0
measures=dict(geometry=json.loads((folder/'checks.json').read_text()),distance_unit='mm',directions=['archive to web','web to archive'])
for kind,key in enumerate(['near','far']):
 data=raw[raw[:,1]==kind]
 samples=[]
 for i in [0,1,2]:
  v=data[data[:,2]==i] if i<2 else data
  a=v[:,3];assert len(a)>0
  samples.append(dict(direction=['archive to web','web to archive','both'][i],count=len(a),p95=round(float(np.percentile(a,95)),4),p99=round(float(np.percentile(a,99)),4),maximum=round(float(max(a)),4),worst_source_mesh=int(v[np.argmax(a),0])))
 measures[key]=samples
measures['degenerate_triangles_in_simplified_parts']=int(log[:,5].sum())
Path('docs/revised-k2/checks.json').write_text(json.dumps(measures,indent=2)+'\n')
