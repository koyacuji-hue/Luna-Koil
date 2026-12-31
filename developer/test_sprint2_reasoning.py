import json, unittest
from sprint2_reasoning import run, PlanError, validate

def step(i,op,*args):return {'id':i,'op':op,'args':list(args)}
def ref(key='input'):return {'ref':key}
def plan(kind,*steps):return {'prediction':kind,'steps':list(steps)}
def packet(a,b):return json.dumps({'alternatives':[a,b]})

class Script:
    def __init__(self,*answers):self.answers=list(answers);self.prompts=[]
    def __call__(self,prompt,system):
        self.prompts.append(prompt)
        return self.answers.pop(0)
class Reasoning(unittest.TestCase):
    def test_unknown_grouping_goal(self):
        data=[{'zone':'north','minutes':4},{'zone':'south','minutes':3},{'zone':'north','minutes':8}]
        script=Script(packet(plan('object',step('s1','group_sum',ref(),'zone','minutes')),plan('object',step('s1','reverse',ref()),step('s2','group_sum',ref('s1'),'zone','minutes'))))
        events=[]
        r=run('Total rehearsal minutes by zone',data,{'north':12,'south':3},script,events.append)
        self.assertEqual(r['status'],'verified');self.assertEqual(r['output'],{'north':12,'south':3})
        self.assertEqual(len(script.prompts),1)
        self.assertIn('alternatives',[x['kind'] for x in events])
        self.assertNotIn('"north":12',script.prompts[0].replace(' ',''))
    def test_filter_and_sum_strategy_replan(self):
        data=[{'amount':9,'category':'train'},{'amount':3,'category':'food'},{'amount':4,'category':'train'}]
        a=plan('number',step('s1','count',ref()))
        b=plan('number',step('s1','map',ref(),'amount'),step('s2','sum',ref('s1')))
        right=plan('number',step('s1','filter',ref(),'category','eq','train'),step('s2','map',ref('s1'),'amount'),step('s3','sum',ref('s2')))
        script=Script(packet(a,b),packet(right,b))
        events=[]
        r=run('Total train expenses only',data,13,script,events.append)
        self.assertEqual(r['output'],13);self.assertEqual(r['status'],'verified')
        self.assertEqual(len(script.prompts),2)
        self.assertIn('output-mismatch',script.prompts[1])
        self.assertEqual([a['expected_match'] for a in r['attempts']],[False,False,True])
        self.assertTrue(any(e['kind']=='replan' for e in events))
    def test_new_text_transform(self):
        a=plan('string',step('s1','lower',ref()),step('s2','split',ref('s1'),','),step('s3','unique',ref('s2')),step('s4','join',ref('s3'),' | '))
        b=plan('string',step('s1','lower',ref()))
        r=run('Normalize comma-separated tags and keep distinct first occurrence','RED,Blue,RED','red | blue',Script(packet(a,b)))
        self.assertEqual(r['status'],'verified')
        self.assertEqual(r['output'],'red | blue')
    def test_deny_unknown_shell_and_forward_refs(self):
        bad=plan('string',step('s1','shell',ref(),'dir'))
        bad2=plan('string',step('s1','lower',ref('s2')))
        good=plan('string',step('s1','strip',ref()))
        script=Script(packet(bad,good),packet(bad2,good))
        events=[]
        out=run('normalize',' x ','x',script,events.append)
        self.assertEqual(out['status'],'unverified')
        self.assertNotIn('step',[e['kind'] for e in events])
    def test_cancellation_propagates(self):
        def stop():raise InterruptedError()
        with self.assertRaises(InterruptedError): run('stop',[2],1,Script(),check=stop)
    def test_mismatch_never_claims_pass(self):
        p=plan('string',step('s1','lower',ref()))
        q=plan('string',step('s1','upper',ref()))
        response=packet(p,q)
        r=run('unknown','x','z',Script(response,response))
        self.assertEqual(r['status'],'unverified');self.assertIsNone(r['output'])
    def test_prediction_wrong(self):
        a=plan('number',step('s1','lower',ref()))
        b=plan('array',step('s1','lower',ref()))
        response=packet(a,b)
        r=run('lower','X','x',Script(response,response))
        self.assertEqual(r['status'],'unverified')
    def test_limits_and_duplicate_json(self):
        with self.assertRaises(PlanError):run('long','x'*5000,'ok',Script())
        with self.assertRaises(PlanError):validate('{"alternatives":[],"alternatives":[]}')

    def test_independent_sort_contract_without_answer(self):
        data=[3,1,2,1]
        a=plan('array',step('s1','sort',ref(),None,False))
        b=plan('array',step('s1','unique',ref()))
        criteria=[{'check':'type','value':'array'},{'check':'sorted','key':None,'descending':False},{'check':'permutation_of_input'}]
        result=run('Sort values ascending, preserving duplicates',data,None,Script(packet(a,b)),criteria=criteria)
        self.assertEqual(result['status'],'verified')
        self.assertEqual(result['output'],[1,1,2,3])
        self.assertEqual(result['evidence']['checker'],'independent_check')
        self.assertFalse(run('Sort',data,None,Script(packet(b,b),packet(b,b)),criteria=criteria)['evidence']['expected_match'])
    def test_compact_controller_prefix_requires_verification(self):
        bad=dict(prediction='array',steps=[['sort','-','desc'],['take','-']])
        another=dict(prediction='array',steps=[['sort','-','asc'],['reverse','-']])
        out=run('Sort descending',[1,3,2],[3,2,1],Script(packet(bad,another)))
        self.assertEqual(out['status'],'verified')
        self.assertEqual(out['attempts'][-1]['prediction_source'],'controller contract')
    def test_compact_forbidden_rejects_all(self):
        bad=dict(prediction='number',steps=[['sum'],['shell','test']])
        good=dict(prediction='number',steps=[['sum']])
        out=run('Sum',[1,2],3,Script(packet(bad,good),packet(good,bad)))
        self.assertEqual(out['status'],'unverified')
        self.assertIsNone(out['output'])
if __name__=='__main__':unittest.main()
