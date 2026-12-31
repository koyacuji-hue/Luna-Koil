import sys
sys.argv.append('--test')
import engine,desktop
result=desktop.plan('Type exactly HELLO42 in the synthetic editor.',engine.infer)
assert result['preview']['draft']=='HELLO42' and not result['preview']['injected'],result
print('Local Qwen -> Luna Hands plan -> synthetic editor verified')
print(result['commands'])
