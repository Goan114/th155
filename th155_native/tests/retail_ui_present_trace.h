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
// Read the animation's own clock independently of the menu count. Do not
// assume an animation newly registered during task iteration ran that tick.
static unsigned member(unsigned item,const char* name){
 if(word(item)==0x0a000020)return table_field(word(item+4),name);
 if(word(item)!=0x0a008000)return 0;
 unsigned object=word(item+4),cls=word(object+0x1c);
 unsigned entry=table_field(word(cls+0x18),name);
 if(!entry || word(entry)!=0x05000002 || (word(entry+4)>>24)!=2)return 0;
 return object+0x2c+8*(word(entry+4)&0xffffff);
}
static void selection(unsigned page){
 unsigned anime=table_value(page,"anime"),data=anime?table_field(anime,"data"):0;
 if(!data || word(data)!=0x08000040)return;
 unsigned list=word(data+4);if(word(list+0x1c)<=6)return;
 unsigned rot=member(word(list+0x18)+8*6,"rot");
 if(rot)fprintf(file,"SELECT %u %d %08x\n",count+1,int(value(page,"count")),word(rot+4));
}
static void sample(){
 if(count>=presentCapacity)return;
 if(!file){FILE* request=0;if(fopen_s(&request,"ui-present.trace","rb"))return;char path[MAX_PATH]={};fgets(path,sizeof path,request);fclose(request);path[strcspn(path,"\r\n")]=0;if(fopen_s(&file,path,"wb"))return;}
 __try{
  seed();const unsigned root=script_root(),menu=root?table_value(root,"menu"):0,loop=root?table_value(root,"loop"):0,graphics=root?table_value(root,"graphics"):0;
  const unsigned cursor=menu?table_value(menu,"cursor"):0,title=menu?table_value(menu,"title"):0,op=title?table_value(title,"op"):0;
  unsigned phase=0,top=0,depth=0,stack=loop?table_field(loop,"env_stack"):0;
  if(stack && word(stack)==0x08000040){unsigned a=word(stack+4);depth=word(a+0x1c);if(depth && depth<16)top=word(word(a+0x18)+8*(depth-1)+4);}
  const char* scenes[]={"title","config","key_config","character_select","music_room","replay_select","practice"};for(unsigned i=0;menu && i<sizeof(scenes)/sizeof(*scenes);++i)if(top && top==table_value(menu,scenes[i]))phase=i+1;
  // Observe the separate per-thread CRT stream after the original update.
  // The context getter is the same one used in the retail RNG diagnostic.
  const auto context=reinterpret_cast<unsigned char* (__cdecl*)()>(0x719663)();
  fprintf(file,"LOGIC %u %u\n",count+1,word(unsigned(context)+0x18));
  fprintf(file,"FPS %u %u\n",count+1,word(0x8dacf8));
  if(phase==4)selection(top);
  if(root && top && top==table_value(root,"vs")){
   unsigned b=table_value(root,"battle"),talk=table_value(root,"talk");
   if(b)fprintf(file,"VS %u %d %d %d %d %d\n",count+1,int(value(b,"count")),int(value(b,"round")),
               int(value(b,"state")),int(value(b,"winner")),talk?int(value(talk,"is_active")):0);
  }
  if(root && top && top==table_value(root,"story")){
   unsigned b=table_value(root,"battle"),talk=table_value(root,"talk");
   if(b)fprintf(file,"STORY %u %d %d %d %d %d\n",count+1,int(value(b,"count")),int(value(top,"stage")),
               int(value(b,"state")),int(value(b,"enable_contact_test")),talk?int(value(talk,"is_active")):0);
  }
  if(root && top && top==table_value(root,"ed")){
   unsigned roll=table_value(top,"staffroll"),talk=table_value(root,"talk");
   fprintf(file,"ED %u %d %d %d\n",count+1,int(value(top,"count")),
           roll?int(value(roll,"current")):0,talk?int(value(talk,"is_active")):0);
  }
  if(phase>=5){
   unsigned item=table_field(top,phase==7?"cursor_item":"cursor"),page=table_field(top,"cursor_page");
   unsigned i=item?member(item,"val"):0,j=page?member(page,"val"):0;
   fprintf(file,"MENU %u %u %d %d\n",count+1,phase,i?int(word(i+4)):-1,j?int(word(j+4)):-1);
  }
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
