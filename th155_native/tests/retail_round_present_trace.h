// Optional read-only round actor clocks on the original Present thread.
#ifndef TH155_RETAIL_ROUND_PRESENT_TRACE_H
#define TH155_RETAIL_ROUND_PRESENT_TRACE_H
namespace RoundPresentTrace {
static void sample() {
 static FILE* file=nullptr;static int previous=-1;static bool done=false;
 if(done)return;
 if(!file){FILE* request=nullptr;if(fopen_s(&request,"round-present.trace","rb"))return;
  char path[MAX_PATH]={};fgets(path,sizeof path,request);fclose(request);path[strcspn(path,"\r\n")]=0;
  if(fopen_s(&file,path,"wb"))return;}
 __try {
  unsigned root=script_root(),battle=root?table_value(root,"battle"):0;
  unsigned tick=battle?table_field(battle,"count"):0,group=battle?table_field(battle,"group_effect"):0;
  if(!tick || !group || *(unsigned*)group!=0x0a008000)return;
  const int count=*(int*)(tick+4);if(count==previous)return;
  if(count>500){fprintf(file,"END %d\n",count);fclose(file);file=nullptr;done=true;return;}
  // SQInstance::_userpointer is the second word of the observer's +0x1c pair.
  unsigned native=*(unsigned*)(*(unsigned*)(group+4)+0x20);if(!native)return;
  unsigned* pool=(unsigned*)(native+0x14);if(pool[1]<pool[0])return;
  const unsigned total=(pool[1]-pool[0])/4;if(total>4096 || pool[3]>total)return;
  // The physical tail includes unused storage; only the active prefix is
  // readable. Birth-frame render connections can precede group membership.
  fprintf(file,"GROUP %d %u %u\n",count,pool[3],total);
  fprintf(file,"ROUND %d",count);
  for(unsigned i=0;i<pool[3];++i){unsigned actor=((unsigned*)pool[0])[i],controller=*(unsigned*)(actor+0x3c);if(!controller)continue;
   unsigned* motion=(unsigned*)(controller+0x1c);if(motion[0]!=1000 && motion[0]!=1001)continue;
   fprintf(file," %u/%u/%u/%u",motion[0],motion[1],motion[2],*(unsigned*)(controller+0x134));}
  fputc('\n',file);fflush(file);previous=count;
 }__except(EXCEPTION_EXECUTE_HANDLER){fprintf(file,"ERROR %08x\n",GetExceptionCode());fflush(file);done=true;}
}
}
#endif
