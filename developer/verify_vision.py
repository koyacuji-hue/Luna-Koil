"""Two opposing synthetic image controls; no desktop capture or personal data."""
import os,sys,struct,zlib,base64
sys.argv.append('--test')
import engine as e
def png(swapped=False):
    width=height=224
    def chunk(t,d):return struct.pack('>I',len(d))+t+d+struct.pack('>I',zlib.crc32(t+d)&0xffffffff)
    colors=[b'\xff\x00\x00',b'\x00\x00\xff']
    if swapped:colors.reverse()
    rows=(b'\x00'+colors[0]*(width//2)+colors[1]*(width//2))*height
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',width,height,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(rows))+chunk(b'IEND',b'')
def query(data,prompt):
    content=[{'type':'image_url','image_url':{'url':'data:image/png;base64,'+base64.b64encode(data).decode()}},{'type':'text','text':prompt}]
    r=e.api(18181,'chat/completions',e.LOCAL,dict(model='luna',messages=[{'role':'user','content':content}],temperature=0,max_tokens=32,chat_template_kwargs={'enable_thinking':False}),timeout=60)
    return r['choices'][0]['message']['content'].strip()
if __name__=='__main__':
    import service as s
    import mind as m
    owner=s.handle({'op':'unlock','code':m.CODE})['ticket']
    for swap,color in [(False,'red'),(True,'blue')]:
        image=base64.b64encode(png(swap)).decode()
        p=s.handle(dict(op='vision_lab',image=image,text='What color is the LEFT half? Reply with a single word, red or blue.'))
        assert 'approval' in p and '224x224' in p['description']
        r=s.handle(dict(op='allow',id=p['approval'],owner=owner))
        result=r['answer']
        print('Expected',color,'observed',result,flush=True)
        assert result.lower().strip(' .!')==color
        assert not r['verified'] and r['dimensions']==[224,224]
    print('Two approved integrated local synthetic vision controls PASS')
