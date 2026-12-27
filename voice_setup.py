"""Consume an ephemeral token on stdin. Persist only setup state and downloaded assets."""
from pathlib import Path
import subprocess,sys,json,os,tempfile

root=Path(__file__).resolve().parent
data=Path(os.environ['STUDIO_DATA'])
def report(status,message):
    with tempfile.NamedTemporaryFile(dir=data,mode='w',delete=False) as tmp:
        json.dump(dict(status=status,message=message),tmp)
    os.replace(tmp.name,data/'voice-status.json')

def main():
    token=sys.stdin.buffer.read(200)
    try:
        result=subprocess.run([sys.executable,str(root/'indic.py'),'setup'],input=token,timeout=1100,
                              stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
        if result.returncode:
            errors=result.stderr.decode(errors='replace').lower()
            if any(word in errors for word in ('gated','401','403','unauthorized','forbidden')):
                report('error','Hugging Face denied access. Accept the IndicF5 terms and check your token permissions.')
            else:
                report('error','Model setup failed during download or CPU synthesis. Check the deployment and retry.')
            return
        report('ready','Hinglish voice ready. Play the sample to check the delivery.')
    except Exception:
        report('error','Voice setup could not finish. Try again.')

if __name__=='__main__': main()
