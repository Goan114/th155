"""Audit PAT/UI/projection grouping against bounded original GPU constants."""
import argparse,json,struct,sys
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tests'))
from check_native_config_layers import mul
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ['packet','capture','output']:p.add_argument('--'+n,type=Path,required=True)
 a=p.parse_args();assert not a.output.exists()
 rows=json.loads(a.packet.read_text().split('|')[1])
 def slot(r):
  if len(r)<27:return 14
  if 100<=r[24]<118:return int(r[24])-100
  return {-2:4,-1.5:13,-1:15,0.5:16,1:17}.get(r[24],14)
 rows.sort(key=lambda r:(slot(r),r[1],r[2]));frames={}
 for filename in ['visuals.bin','select-localized.bin']:
  with(ROOT/'build/prepared-resources'/filename).open('rb')as f:
   assert f.read(8)==b'TH155V02';count,=struct.unpack('<I',f.read(4))
   for _ in range(count):w,h,fmt,n=struct.unpack('<4I',f.read(16));f.seek(n,1)
   count,=struct.unpack('<I',f.read(4));f.seek(count*12,1);count,=struct.unpack('<I',f.read(4))
   for _ in range(count):
    atlas,motion,take,key,bank,n=struct.unpack('<6I',f.read(24));frames[(atlas,bank,motion,take,key)]=[struct.unpack('<I10fII2f',f.read(60))for _ in range(n)]
 f32=np.float32;identity=np.eye(4,dtype='f4');projection=identity.copy();projection[0,0]=f32(1/640);projection[1,1]=f32(-1/360);projection[2,2]=f32(1/1280);projection[3,:3]=[-1,1,.5]
 def world(r):
  shift=identity.copy();shift[3,:2]=[-f32(r[7]),-f32(r[8])];scale=identity.copy();scale[0,0]=f32(r[5]);scale[1,1]=f32(r[6]);local=mul(shift,scale)
  shift[3,:2]=[f32(f32(r[7])+f32(r[3])),f32(f32(r[8])+f32(r[4]))];local=mul(local,shift)
  if len(r)==28:w=np.array(r[27][0],dtype='f4').reshape(4,4)
  else:
   w=identity.copy();w[0,0]=f32(r[9]);w[1,1]=f32(r[10]);w[3,:2]=[f32(r[11]),f32(r[12])]
   if len(r)>=27:w[0,1]=f32(r[25]);w[1,0]=f32(r[26])
  return mul(local,w)
 checks=[];draw=0
 # The actual input trace verifies the first twelve sprite draws have matching
 # ordering/dimensions. Later zero-alpha omissions require separate pairing.
 for r in rows[:12]:
  if r[0]!=-3 or len(r)==28 and r[27][4]:draw+=1;continue
  for layer in frames[(r[17],r[18],r[19],r[20],r[21])]:
   v=layer[1:11];local=np.array([v[4],v[5],0,0,v[6],v[7],0,0,0,0,1,0,v[8],v[9],0,1],dtype='f4').reshape(4,4);w=world(r)
   old=mul(local,mul(w,projection));new=mul(mul(local,w),projection);ref=np.fromfile(a.capture/f'draw-{draw:03d}-vs0.bin',np.float32,count=16).reshape(4,4)
   checks.append(dict(draw=draw,atlas=r[17],motion=r[19],old_matrix_word_differences=int((old.view('u4')!=ref.view('u4')).sum()),new_matrix_word_differences=int((new.view('u4')!=ref.view('u4')).sum()),old_translation=old[3].tolist(),new_translation=new[3].tolist(),original_translation=ref[3].tolist()));draw+=1
 result=dict(scope=__doc__,checks=checks,original_differences=sum(c['old_matrix_word_differences']for c in checks),reassociated_differences=sum(c['new_matrix_word_differences']for c in checks),game_source_changed_during_audit=False)
 a.output.write_text(json.dumps(result,indent=2)+'\n','utf8');print(json.dumps(result))
if __name__=='__main__':main()
