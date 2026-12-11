// Diagnostic-only Present telemetry. No VM calls, clocks, input or state writes.
#ifndef TH155_RETAIL_UI_PRESENT_TRACE_H
#define TH155_RETAIL_UI_PRESENT_TRACE_H
namespace UiPresentTrace {
static FILE* file;static unsigned count;static bool seedSaved;
static unsigned word(unsigned p){return *reinterpret_cast<const unsigned*>(p);}
static unsigned value(unsigned table,const char* key){unsigned slot=table_field(table,key);return slot?word(slot+4):0;}
static void seed(){
 if(seedSaved)return;
 const unsigned pool=word(0x8db0c4);if(!pool)return;const unsigned begin=word(pool),end=word(pool+4),n=(end-begin)/4;if(n==0 || n>255 || begin>end)return;
 unsigned common=0,witnesses=0;
 for(unsigned i=0;i<n;++i){const unsigned slot=word(begin+4*i),wrapper=word(slot+4),state=word(wrapper+4);if(word(state+2496)!=624)continue;
  for(unsigned flip=0;flip<2;++flip){unsigned candidate=word(state)^flip;
   if(1812433253u*(candidate^(candidate>>30))+1==word(state+4) && candidate%(i+1)==0){candidate/=i+1;if(common && common!=candidate)return;common=candidate;++witnesses;}}
 }
 if(witnesses>=3){fprintf(file,"SEED %u %u %u %u\n",common,n,unsigned(*reinterpret_cast<unsigned char*>(pool+12)),witnesses);seedSaved=true;}
}
static void sample(){
 if(count>=8192)return;
 if(!file){FILE* request=0;if(fopen_s(&request,"ui-present.trace","rb"))return;char path[MAX_PATH]={};fgets(path,sizeof path,request);fclose(request);path[strcspn(path,"\r\n")]=0;if(fopen_s(&file,path,"wb"))return;}
 __try{
  seed();const unsigned root=script_root(),menu=root?table_value(root,"menu"):0,loop=root?table_value(root,"loop"):0,graphics=root?table_value(root,"graphics"):0;
  const unsigned cursor=menu?table_value(menu,"cursor"):0,title=menu?table_value(menu,"title"):0,op=title?table_value(title,"op"):0;
  unsigned phase=0,top=0,depth=0,stack=loop?table_field(loop,"env_stack"):0;
  if(stack && word(stack)==0x08000040){unsigned a=word(stack+4);depth=word(a+0x1c);if(depth && depth<16)top=word(word(a+0x18)+8*(depth-1)+4);}
  const char* scenes[]={"title","config","key_config","character_select"};for(unsigned i=0;menu && i<4;++i)if(top && top==table_value(menu,scenes[i]))phase=i+1;
  int input[14]={};bool inputValid=false;unsigned slot=root?table_field(root,"input_all"):0;
  if(slot && word(slot)==0x0a008000){unsigned p=word(word(slot+4)+0x20);if(p){memcpy(input,reinterpret_cast<void*>(p+4),sizeof input);inputValid=true;}}
  unsigned rgba[4]={},visible=0,fade=graphics?table_field(graphics,"fade_rect"):0;
  if(fade && word(fade)==0x0a008000){unsigned p=word(word(fade+4)+0x20);if(p){memcpy(rgba,reinterpret_cast<void*>(p+0x50),16);visible=*reinterpret_cast<unsigned char*>(p+0x64);}}
  fprintf(file,"UI %u %u %u %d %u %08x %08x %08x %08x %08x %u",count++,phase,depth,op?int(value(op,"current")):-1,op?value(op,"begin"):0,cursor?value(cursor,"rot"):0,cursor?value(cursor,"x"):0,cursor?value(cursor,"y"):0,cursor?value(cursor,"scale"):0,rgba[3],visible);
  fprintf(file," %u",inputValid);for(int v:input)fprintf(file," %d",v);fputc('\n',file);fflush(file);
 }__except(EXCEPTION_EXECUTE_HANDLER){fprintf(file,"ERROR %u %08x\n",count++,GetExceptionCode());fflush(file);}
}
}
#endif
