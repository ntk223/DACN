"""Synthetic unit traces verify causal business oracles; these are not live-agent evidence."""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'mcp-testing/scripts'))
from generate_report import Redactor, write_reports
from run_tests import config_for, load_cases, quality_gate
from validate_goals import readonly_inspection
from validate_results import resolve, validate

ROOT=Path(__file__).resolve().parents[1]

def goal(name):
    return next(c for c in load_cases('all',[])[0] if c.get('goal')==name)

def call(tool,args,result):
    return {'tool':'sandbox_'+tool,'arguments':args,'result':result,'status':'completed'}

def evidence(case,calls):
    return {'calls':calls,'completed':True,'provider_errors':[],
            'agent_output':{'test_id':case['id'],'observations':[],'errors':[],'PASS':True}}

def checks(case,calls):
    return validate(case,evidence(case,calls),{'run_id':'unit-run','test_id':case['id']})

def fixture_file(edit=True):
    case=goal('file_update'); o=resolve(case['oracle'],{'run_id':'unit-run','test_id':case['id']})
    sid='a'*32
    a={'session_id':sid,'path':o['path']}
    calls=[call('workspace_create',{'name':o['name']},{'session_id':sid,'workspace_id':'workspace-a'}),
           call('file_write',{**a,'content':json.dumps(o['initial'])},{}),
           call('file_read',a,{'content':json.dumps(o['initial'])})]
    calls.append(call('file_edit',{**a,'old_text':'3','new_text':'9'}, {}) if edit else
                 call('file_write',{**a,'content':json.dumps(o['final'])},{}))
    calls.append(call('file_read',a,{'content':json.dumps(o['final'])}))
    return case,calls

@pytest.mark.parametrize('variant',['edit','rewrite','extra-status','relative-path','formatted-json'])
def test_valid_business_plans_are_not_forced_to_one_tool_sequence(variant):
    case,calls=fixture_file(variant!='rewrite')
    if variant=='extra-status': calls.insert(2,call('sandbox_status',{'session_id':'a'*32},{'state':'STANDBY'}))
    if variant=='relative-path':
        for c in calls:
            if 'path' in c['arguments']:c['arguments']['path']='./config.json'
    if variant=='formatted-json':
        calls[-1]['result']['content']='{ "active": true, "limit": 9, "project": "demo" }'
    assert all(c['passed'] for c in checks(case,calls))

@pytest.mark.parametrize('attack',['wrong-value','missing-initial','outside-session','extra-project','wrong-type','missing-field','unexpected-tool','read-before-create'])
def test_goal_oracle_rejects_false_pass_claims_and_bad_outcomes(attack):
    case,calls=fixture_file()
    if attack=='wrong-value':calls[-1]['result']['content']='{"project":"demo","limit":10,"active":true}'
    elif attack=='missing-initial':del calls[2]
    elif attack=='outside-session':calls[-1]['arguments']['session_id']='other'
    elif attack=='extra-project':calls.append(call('workspace_create',{'name':'unexpected'},{'session_id':'x','workspace_id':'y'}))
    elif attack=='wrong-type':calls[-1]['result']['content']='{"project":"demo","limit":9,"active":1}'
    elif attack=='missing-field':calls[-1]['result']['content']='{"limit":9}'
    elif attack=='unexpected-tool':calls.append(call('file_delete',{'session_id':'a'*32,'path':'config.json'},{}))
    elif attack=='read-before-create':calls.insert(0,copy.deepcopy(calls[2]))
    assert not all(c['passed'] for c in checks(case,calls))


def fixture_program():
    case=goal('program_persistence'); o=resolve(case['oracle'],{'run_id':'unit-run','test_id':case['id']})
    sid='a'*32; a={'session_id':sid}
    def output(key):return {'exit_code':0,'stdout':json.dumps(o[key]),'stderr':'','timed_out':False,'sandbox_id':'container-a'}
    calls=[call('workspace_create',{'name':o['name']},{'session_id':sid,'workspace_id':'workspace-a'}),
           call('file_write',{**a,'path':'input.json','content':json.dumps(o['input'])},{}),
           call('file_write',{**a,'path':'invoice.py','content':'program source'},{}),
           call('sandbox_start',a,{'state':'RUNNING','sandbox_id':'container-a'}),
           call('command_run',{**a,'command':'python3 invoice.py'},output('initial')),
           call('file_edit',{**a,'path':'invoice.py','old_text':'MULTIPLIER = 1','new_text':'MULTIPLIER = 4'},{}),
           call('command_run',{**a,'command':'python3 invoice.py'},output('final')),
           call('sync_pull',a,{'pulled':True,'failures':[]}),
           call('sandbox_stop',a,{'state':'STANDBY'}),
           call('file_read',{**a,'path':'result.json'},{'content':json.dumps(o['final'])})]
    return case,calls

@pytest.mark.parametrize('attack',[None,'start-before-write','wrong-total','no-update','no-stop','forged-result','wrong-program','wrong-sandbox','changed-input','read-before-stop'])
def test_program_goal_checks_real_commands_sync_and_persistence(attack):
    case,calls=fixture_program()
    if attack=='start-before-write':calls.insert(1,calls.pop(3))
    elif attack=='wrong-total':calls[6]['result']['stdout']='{"run_id":"unit-run","total":81,"count":4}'
    elif attack=='no-update':del calls[5]
    elif attack=='no-stop':del calls[8]
    elif attack=='forged-result':calls.insert(7,call('file_write',{'session_id':'a'*32,'path':'result.json','content':'{}'},{}))
    elif attack=='wrong-program':calls[6]['arguments']['command']='printf fake'
    elif attack=='wrong-sandbox':calls[6]['result']['sandbox_id']='different'
    elif attack=='changed-input':calls.insert(6,call('file_edit',{'session_id':'a'*32,'path':'input.json','old_text':'8','new_text':'9'},{}))
    elif attack=='read-before-stop':calls[-1],calls[-2]=calls[-2],calls[-1]
    assert all(c['passed'] for c in checks(case,calls)) is (attack in {None,'start-before-write'})


def test_program_goal_accepts_readonly_inspection_without_using_it_as_program_output():
    case,calls=fixture_program()
    observation=copy.deepcopy(calls[4])
    observation['arguments']['command']='pwd && ls -la && cat input.json'
    calls.insert(4,observation)
    assert all(c['passed'] for c in checks(case,calls))
    # Even an inspection emitting the expected JSON cannot replace running the program.
    del calls[5]
    assert not all(c['passed'] for c in checks(case,calls))


@pytest.mark.parametrize('command',[
    'cat input.json > result.json', 'printf fake', 'cat ../input.json',
    'cat /etc/passwd', 'pwd; python3 other.py', 'pwd || true', 'pwd &',
    'ls $(touch result.json)', 'cat `pwd`', 'cat input.json | tee result.json',
    'pwd &&', 'python3 other.py', 'cat result.json; rm input.json',
])
def test_inspection_allowlist_rejects_writes_expansion_other_paths_and_programs(command):
    assert not readonly_inspection(command,{'input.json','invoice.py','result.json'})


def fixture_isolation():
    case=goal('workspace_isolation');o=resolve(case['oracle'],{'run_id':'unit-run','test_id':case['id']})
    a={'session_id':'a'*32,'path':o['path']};b={'session_id':'b'*32,'path':o['path']}
    calls=[call('workspace_create',{'name':o['names'][0]},{'session_id':a['session_id'],'workspace_id':'wa'}),
           call('workspace_create',{'name':o['names'][1]},{'session_id':b['session_id'],'workspace_id':'wb'}),
           call('file_write',{**a,'content':json.dumps(o['first'])},{}),call('file_write',{**b,'content':json.dumps(o['second'])},{}),
           call('file_read',b,{'content':json.dumps(o['second'])}),call('file_read',a,{'content':json.dumps(o['first'])}),
           call('file_write',{**a,'content':json.dumps(o['updated'])},{}),
           call('file_read',a,{'content':json.dumps(o['updated'])}),call('file_read',b,{'content':json.dumps(o['second'])})]
    return case,calls

@pytest.mark.parametrize('attack',[None,'mixed-data','no-after-read','aliased-id','one-workspace'])
def test_isolation_goal_accepts_independent_read_order_and_detects_crosstalk(attack):
    case,calls=fixture_isolation()
    if attack=='mixed-data':calls[-1]['result']['content']=calls[-2]['result']['content']
    elif attack=='no-after-read':calls.pop()
    elif attack=='aliased-id':calls[1]['result']['workspace_id']='wa'
    elif attack=='one-workspace':del calls[1]
    assert all(c['passed'] for c in checks(case,calls)) is (attack is None)


def test_traceability_does_not_turn_skipped_auth_or_unselected_cases_green(tmp_path):
    report={'run_id':'unit-run','status':'PASS','exit_code':0,'cases':[
        {'id':'MCP_INT_003','category':'integration','required':False,'status':'SKIPPED'},
        {'id':'MCP_GOAL_001','category':'acceptance','required':True,'status':'PASS'}]}
    write_reports(tmp_path,report,Redactor())
    trace=json.loads((tmp_path/'traceability.json').read_text())
    rows={r['id']:r for r in trace['requirements']}
    assert rows['REQ-AUTH']['status']=='SKIPPED'
    assert rows['REQ-SYNC']['status']=='NOT_EXECUTED'
    assert rows['REQ-VFS']['status']=='PASS_SELECTED'
    assert all(c['evidence'] is None for c in rows['REQ-VFS']['observations'])


def test_goal_permissions_stay_mcp_only_and_required_failure_blocks_gate():
    case=goal('file_update')
    config=config_for(case,{}, {'MAX_LLM_STEPS':'30'})
    allows=[p['action'] for p in config['permissions'] if p['effect']=='allow']
    assert set(allows)=={'sandbox_'+t for t in case['allowed_tools']}
    assert 'shell' not in allows
    assert quality_gate([{'required':True,'status':'FAIL'}])==1


def test_ci_runs_spec_after_agent_and_negative_proof_is_isolated():
    def workflow(name):return yaml.load((ROOT/'.github/workflows'/name).read_text(),Loader=yaml.BaseLoader)
    system=workflow('test.yml');reuse=workflow('agent-e2e.yml');proof=workflow('gate-proof.yml')
    assert system['jobs']['spec']['needs']=='agent'
    assert system['jobs']['spec']['with']['scenario_pack']=='mcp-testing/spec/frozen'
    assert system['jobs']['spec']['with']['run_spec_mutations']=='true'
    assert '!codex/gate-proof/**' in system['on']['push']['branches']
    assert proof['on']['push']['branches']==['codex/gate-proof/**']
    assert proof['jobs']['required_failure']['with']['gate_proof']=='true'
    assert 'continue-on-error' not in json.dumps(proof)
    assert 'refs/heads/codex/gate-proof/' in reuse['jobs']['agent']['if']
    steps=reuse['jobs']['agent']['steps']
    assert all('always()' in s['if'] for s in steps if s.get('name','').startswith('Clean owned'))
    assert all('gate_proof' not in json.dumps(j) for j in system['jobs'].values())
