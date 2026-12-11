/* Diagnostic ELF32 interposer for Mesa22.3.6's LLVM setup functions.
 * Records unchanged input vertices and actual output coefficients for one
 * armed frame. No Mesa/LLVM headers, privileges, or target-library patches.
 */
typedef unsigned size_t;
typedef struct _IO_FILE FILE;
extern void *dlsym(void*,const char*);
extern char *getenv(const char*);
extern int open(const char*,int,...);
extern int close(int);
extern void *mmap(void*,size_t,int,int,int,long);
extern int strncmp(const char*,const char*,size_t);
extern FILE *fopen(const char*,const char*);
extern size_t fwrite(const void*,size_t,size_t,FILE*);
extern int fclose(FILE*);
extern int fflush(FILE*);
extern void *memcpy(void*,const void*,size_t);
extern void *memset(void*,int,size_t);
typedef void (*Setup)(const void*,const void*,const void*,unsigned,void*,void*,void*,const void*);
static Setup original[64];
static unsigned slots,rows;
static volatile int log_lock;
static volatile unsigned* arm_flag;
static const char* output_path;
static FILE* trace_file;
struct Record {unsigned head[4];unsigned key[16];unsigned vertex[3][12];unsigned coefficients[3][12];};
static void invoke(unsigned slot,const void* v0,const void* v1,const void* v2,unsigned facing,void* a0,void* dx,void* dy,const void* key){
    original[slot](v0,v1,v2,facing,a0,dx,dy,key);
    unsigned n=(*(const unsigned*)key>>16)&255;
    if(!arm_flag || !*arm_flag || n<1 || n>2)return;
    unsigned size=*(const unsigned*)key&65535,offset=size-n*4,max_source=0;
    if(size>64 || offset>size)return;
    for(unsigned i=0;i<n;++i){unsigned source=(*(const unsigned*)((const char*)key+offset+i*4)>>8)&255;if(source>max_source)max_source=source;}
    if(max_source>2)return;
    while(__sync_lock_test_and_set(&log_lock,1)){}
    if(rows<2048){if(!trace_file && output_path)trace_file=fopen(output_path,"wb");FILE* f=trace_file;
        if(f){struct Record r;memset(&r,0,sizeof(r));r.head[0]=rows;r.head[1]=slot;r.head[2]=facing;r.head[3]=n;
            memcpy(r.key,key,size);memcpy(r.vertex[0],v0,(max_source+1)*16);memcpy(r.vertex[1],v1,(max_source+1)*16);memcpy(r.vertex[2],v2,(max_source+1)*16);
            memcpy(r.coefficients[0],a0,(n+1)*16);memcpy(r.coefficients[1],dx,(n+1)*16);memcpy(r.coefficients[2],dy,(n+1)*16);
            if(!rows)fwrite("TH155LPS",1,8,f);fwrite(&r,1,sizeof(r),f);fflush(f);++rows;
        }
    }
    __sync_lock_release(&log_lock);
}
#define WRAP(N) static void wrap##N(const void*a,const void*b,const void*c,unsigned d,void*e,void*f,void*g,const void*h){invoke(N,a,b,c,d,e,f,g,h);}
WRAP(0)
WRAP(1)
WRAP(2)
WRAP(3)
WRAP(4)
WRAP(5)
WRAP(6)
WRAP(7)
WRAP(8)
WRAP(9)
WRAP(10)
WRAP(11)
WRAP(12)
WRAP(13)
WRAP(14)
WRAP(15)
WRAP(16)
WRAP(17)
WRAP(18)
WRAP(19)
WRAP(20)
WRAP(21)
WRAP(22)
WRAP(23)
WRAP(24)
WRAP(25)
WRAP(26)
WRAP(27)
WRAP(28)
WRAP(29)
WRAP(30)
WRAP(31)
WRAP(32)
WRAP(33)
WRAP(34)
WRAP(35)
WRAP(36)
WRAP(37)
WRAP(38)
WRAP(39)
WRAP(40)
WRAP(41)
WRAP(42)
WRAP(43)
WRAP(44)
WRAP(45)
WRAP(46)
WRAP(47)
WRAP(48)
WRAP(49)
WRAP(50)
WRAP(51)
WRAP(52)
WRAP(53)
WRAP(54)
WRAP(55)
WRAP(56)
WRAP(57)
WRAP(58)
WRAP(59)
WRAP(60)
WRAP(61)
WRAP(62)
WRAP(63)
static Setup wrappers[64]={wrap0,wrap1,wrap2,wrap3,wrap4,wrap5,wrap6,wrap7,wrap8,wrap9,wrap10,wrap11,wrap12,wrap13,wrap14,wrap15,wrap16,wrap17,wrap18,wrap19,wrap20,wrap21,wrap22,wrap23,wrap24,wrap25,wrap26,wrap27,wrap28,wrap29,wrap30,wrap31,wrap32,wrap33,wrap34,wrap35,wrap36,wrap37,wrap38,wrap39,wrap40,wrap41,wrap42,wrap43,wrap44,wrap45,wrap46,wrap47,wrap48,wrap49,wrap50,wrap51,wrap52,wrap53,wrap54,wrap55,wrap56,wrap57,wrap58,wrap59,wrap60,wrap61,wrap62,wrap63};

void *LLVMGetPointerToGlobal(void* engine,void* value){
    typedef void*(*Lookup)(void*,void*);typedef const char*(*Name)(void*);
    static Lookup real;static Name get_name;
    if(!real)real=(Lookup)dlsym((void*)-1,"LLVMGetPointerToGlobal");
    if(!get_name)get_name=(Name)dlsym((void*)-1,"LLVMGetValueName");
    if(!arm_flag){const char* path=getenv("TH155_SETUP_TRACE_ARM");output_path=getenv("TH155_SETUP_TRACE_OUTPUT");if(path){int fd=open(path,0);if(fd>=0){void* flag=mmap(0,4096,1,1,fd,0);close(fd);if(flag!=(void*)-1)arm_flag=(volatile unsigned*)flag;}}}
    void* result=real(engine,value);const char* name=get_name(value);
    if(name && !strncmp(name,"setup_variant_",14)){
        for(unsigned i=0;i<slots;++i)if((void*)original[i]==result)return (void*)wrappers[i];
        if(slots<64){unsigned slot=slots++;original[slot]=(Setup)result;const char* path=getenv("TH155_SETUP_VARIANTS");FILE* f=path?fopen(path,"ab"):0;
            if(f){unsigned len=0;while(name[len])++len;fwrite(name,1,len,f);fwrite("\n",1,1,f);fclose(f);}return (void*)wrappers[slot];}
    }
    return result;
}
