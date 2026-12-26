import socket,ssl,threading,base64,sys,email,json
import os,subprocess,tempfile
D=tempfile.mkdtemp()
subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','2','-subj','/CN=localhost','-keyout',D+'/k.pem','-out',D+'/c.pem'],check=True,capture_output=True)
ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.load_cert_chain(D+'/c.pem',D+'/k.pem')
OUT=[]
def serve(port,mode,need_auth=True,reject_rcpt=False):
    s=socket.socket();s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1);s.bind(('127.0.0.1',port));s.listen(5)
    def handle(c):
        if mode=='ssl': c=ctx.wrap_socket(c,server_side=True)
        f=c.makefile('rwb',buffering=0)
        def w(t):
            c.sendall((t+'\r\n').encode())
        def rl():
            return f.readline().decode().rstrip('\r\n')
        w('220 fake ESMTP');auth=False;secure=(mode=='ssl')
        while True:
            l=rl()
            if not l: return
            u=l.upper()
            if u.startswith('EHLO'):
                w('250-fake');
                if mode=='starttls' and not secure: w('250-STARTTLS')
                w('250 AUTH LOGIN')
            elif u=='STARTTLS':
                w('220 go');c=ctx.wrap_socket(c,server_side=True);f=c.makefile('rwb',buffering=0);secure=True
            elif u=='AUTH LOGIN':
                w('334 VXNlcm5hbWU6');usr=base64.b64decode(rl()).decode();w('334 UGFzc3dvcmQ6');pw=base64.b64decode(rl()).decode()
                if pw=='good': auth=True;w('235 ok')
                else: w('535 bad creds')
            elif u.startswith('MAIL FROM'):
                if need_auth and not auth: w('530 auth required')
                else: w('250 ok')
            elif u.startswith('RCPT TO'):
                w('550 no such user' if reject_rcpt else '250 ok')
            elif u=='DATA':
                w('354 go');buf=bytearray()
                while not buf.endswith(b'\r\n.\r\n'):
                    d=c.recv(65536)
                    if not d: return
                    buf+=d
                OUT.append(buf.decode());open('/tmp/last.eml','w').write(buf.decode());w('250 queued')
            elif u=='QUIT': w('221 bye');return
    def loop():
        while True:
            c,_=s.accept();threading.Thread(target=handle,args=(c,),daemon=True).start()
    threading.Thread(target=loop,daemon=True).start()
serve(2525,'plain');serve(4650,'ssl');serve(5870,'starttls');serve(2526,'plain',True,True)
import time
while True: time.sleep(1)
