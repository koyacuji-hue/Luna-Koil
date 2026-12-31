"""Synthetic browser-only acceptance. No inference process, no user browser."""
import sprint2_perception as p

def raises(kind,fn):
    try:fn()
    except kind:return
    raise AssertionError('Expected denial')

def verify():
    raises(PermissionError,lambda:p.run_browser('LUNA TEST',False))
    raises(ValueError,lambda:p.run_browser('https://example.com',True))
    raises(ValueError,lambda:p.run_browser('A\nB',True))
    raises(ValueError,lambda:p.run_browser('A'*41,True))
    def halt():raise InterruptedError()
    raises(InterruptedError,lambda:p.run_browser('LUNA TEST',True,halt))
    evidence=p.run_browser('LUNA TEST',True)
    assert evidence['domVerified'] and evidence['actual']=='LUNA TEST'
    assert evidence['clicks']==1 and evidence['keyboardEvents']==1
    assert evidence['visualChanged'] and evidence['ocrMatched']
    assert evidence['globalInput'] is False and evidence['externalNavigation'] is False
    calls=0
    def interrupt():
        nonlocal calls
        calls+=1
        if calls>=4:raise InterruptedError()
    raises(InterruptedError,lambda:p.run_browser('STOP TEST',True,interrupt))
    print('PASS: browser owner-approval, invalid scope, owned target pointer/key, independent DOM, rendered crop OCR, interruption',evidence)
if __name__=='__main__':verify()
