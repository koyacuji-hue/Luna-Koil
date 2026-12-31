"""Compile unambiguous typed clauses to existing validated data operations only."""
import re
WORDS={w:i for i,w in enumerate('zero one two three four five six seven eight nine ten eleven twelve'.split())}
def value(word):
    if word in WORDS:return WORDS[word]
    if re.fullmatch(r'-?\d{1,8}',word):return int(word)
    raise ValueError('Unknown number')

def clauses(goal,kind):
    text=goal.strip().rstrip('.?!')
    if re.search(r'\b(?:not|except|unless|ignore|without|exclude|skip)\b',text,re.I):return
    steps=[]
    def push(op,*args):
        steps.append(dict(id='s'+str(len(steps)+1),op=op,args=[{'ref':'s'+str(len(steps)) if steps else 'input'},*args]))
    if kind=='number':
        for part in re.split(r'\s*(?:,?\s+then\s+|,\s*)',text.lower()):
            match=re.fullmatch(r'(multiply|divide|add|subtract)(?: (?:it|the [a-z]+))?(?: by)? (-?\w+)',part)
            if not match:return
            push(match[1],value(match[2]))
    elif kind=='array':
        group=re.fullmatch(r'group by (\w+) (?:and|then) (count|sum) (\w+)',text,re.I)
        filter_=re.fullmatch(r'(select|return|count) (?:the )?(?:records|rows|entries) (?:with|where|whose) (\w+) (greater than|less than|equal to|at least|at most) (-?\w+)',text,re.I)
        power=re.fullmatch(r'(?:(?:return|find|compute) (?:the )?)?(sum|average|maximum|minimum) of squared \w+',text,re.I)
        if group:
            key,op,field=group.groups()
            if op.lower()=='count':push('group_count',key)
            else:push('group_sum',key,field)
            kind='object'
        elif filter_:
            verb,key,comparison,num=filter_.groups()
            push('filter',key,{'greater than':'gt','less than':'lt','equal to':'eq','at least':'ge','at most':'le'}[comparison.lower()],value(num.lower()))
            if verb.lower()=='count':push('count');kind='number'
        elif power:
            push('squares')
            op=power[1].lower()
            push({'maximum':'max','minimum':'min'}.get(op,op))
            kind='number'
        else:
            for part in re.split(r'\s+then\s+',text.lower()):
                if kind!='array':return
                part=re.sub('^(return |find )?(the )?','',part)
                if part in ('flatten twice','flatten three times'):
                    for _ in range(2 if part.endswith('twice') else 3):push('flatten')
                elif part in ('flatten','reverse','unique','lengths','squares'):push(part)
                elif part in ('count','sum','average','maximum','minimum'):
                    push({'maximum':'max','minimum':'min'}.get(part,part));kind='number'
                else:return
    else:return
    if 1<=len(steps)<=6:return dict(prediction=kind,steps=steps)
