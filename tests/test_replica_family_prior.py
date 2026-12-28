"""V10 prior pooling: equal posterior prior mass per replica family (service + pods), not per entity.

Run in a child interpreter with DATASET_PROFILE=aiops2025 so the global profile never leaks into
other pytest tests (which must stay in the RCA100 profile).
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = str(Path(__file__).resolve().parents[1])

CHILD = r"""
import numpy as np
from gama.config import Modules
from gama.core.belief import ANOM, Model
from pipeline.calibration import belief as bd

m = Model(Modules.parse('core'))
m.members = {'svcA-0': 'svcA', 'svcA-1': 'svcA', 'svcA-2': 'svcA',
             'svcB-0': 'svcB', 'svcB-1': 'svcB'}
H = ([{'entity': e, 'level': 'service', 'type': 'ANOMALY'} for e in
      ('svcA', 'svcA-0', 'svcA-1', 'svcA-2', 'svcB', 'svcB-0', 'svcB-1', 'node-1')]
     + [{'entity': None, 'level': None, 'type': None}])
p = np.exp(m.prior(H))
assert abs(p[-1] - bd.H0_PRIOR) < 1e-12
assert abs(p[:-1].sum() - (1 - bd.H0_PRIOR)) < 1e-12
families = {'svcA': 0.0, 'svcB': 0.0, 'node-1': 0.0}
for h, x in zip(H[:-1], p[:-1]):
    families[m.members.get(h['entity'], h['entity'])] += x
assert len({round(v, 12) for v in families.values()}) == 1, families
# Service and each of its pods share the family's single prior share equally.
assert abs(p[0] - p[1]) < 1e-12
# Without memberships (RCA100 path), every entity gets one equal share.
m.members = {}
q = np.exp(m.prior(H))
ents = [h['entity'] for h in H[:-1]]
assert len({round(sum(x for h, x in zip(ents, q[:-1]) if h == e), 12) for e in set(ents)}) == 1
print('V10 replica-family prior: PASS')
"""


def test_replica_family_prior():
    env = {**os.environ, "DATASET_PROFILE": "aiops2025", "PYTHONHASHSEED": "0"}
    env["PYTHONPATH"] = ROOT + os.pathsep + env.get("PYTHONPATH", "")
    p = subprocess.run([sys.executable, "-c", CHILD], capture_output=True, text=True, env=env, cwd=ROOT)
    assert p.returncode == 0, p.stdout + p.stderr
    assert "V10 replica-family prior: PASS" in p.stdout


if __name__ == "__main__":
    test_replica_family_prior()
