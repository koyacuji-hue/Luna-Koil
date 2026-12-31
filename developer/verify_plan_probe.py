import sys,json
sys.argv.append('--test')
import engine as e,sprint2_reasoning as r
for goal,data in [('Sum only positive numbers',[12,-4,8,-2,10]),('Arrange these numbers in descending order, keeping duplicates',[5,2,5,-1,8]),('Total hours per department',[{'department':'art','hours':4},{'department':'design','hours':5},{'department':'art','hours':7}])]:
 prompt=r.SCHEMA+'\nGoal: '+json.dumps(goal)+'\nInput JSON: '+json.dumps(data)
 result=e.infer(prompt,r.SYSTEM,response_format={'type':'json_object','schema':r.PLAN_SCHEMA})
 print('STRUCTURED',result,flush=True)
 try:
  plans=r.validate(result)
  for plan in plans:
   try:print('EVALUATION',r.evaluate(plan,data,lambda:None,lambda x:None),flush=True)
   except Exception as ex:print('EVAL ERROR',type(ex).__name__,str(ex),flush=True)
 except Exception as ex:print('VALIDATION ERROR',type(ex).__name__,str(ex),flush=True)
