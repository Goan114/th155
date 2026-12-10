// Included inside the original observer's private namespace, after its raw-memory helpers.
std::map<Word,std::vector<ScriptStateAudit::Field>> auditSchemas;
std::map<Word,std::vector<ScriptStateAudit::Field>> auditAdapters;
#ifdef TH155_AUDIT_VALUE_ARRAYS
void audit_value_arrays(FILE* out,Word owner,int count,unsigned side,unsigned role){
    const char* names[]=TH155_AUDIT_VALUE_ARRAYS;
    for(unsigned j=0;names[j];++j){const Word slot=member(owner,names[j]);
        if(slot && word(slot)!=arrayType){std::fprintf(out,"AUDIT_ERROR value_array_not_array %s\n",names[j]);continue;}
        const Word array=slot?word(slot+4):0,begin=array?word(array+0x18):0,size=array?word(array+0x1c):0;
        if(size>256){std::fprintf(out,"AUDIT_ERROR value_array_bound\n");continue;}
        std::fprintf(out,"AUDIT_VALUES %d %u %u ",count,side,role);
        for(const char* p=names[j];*p;++p)std::fprintf(out,"%02x",unsigned(static_cast<unsigned char>(*p)));
        std::fprintf(out," %u %u",unsigned(slot!=0),size);
        for(Word i=0;i<size;++i){Object value=object(begin+8*i);if(value.type==0x08010000)value=object(value.value+0x0c);
            if(value.type==0x01000001)value.value=0;else if(!ScriptStateAudit::primitive(value.type)){value.type=0xffffffff;value.value=0;}
            std::fprintf(out," %08x:%08x",value.type,value.value);
        }std::fputc('\n',out);
    }
}
#endif
#if defined(TH155_AUDIT_ARRAY_WATCH) && TH155_AUDIT_ARRAY_WATCH
struct ArrayChild {Word native,script,group;bool ended;};
std::map<Word,std::vector<ArrayChild>> arrayChildren;
std::pair<Word,Word> array_field(Word actor,const char* path){
    const char* dot=std::strchr(path,'.');const std::string name(path,dot?dot-path:std::strlen(path));Word at=member(actor,name.c_str());
    if(dot && at && word(at)!=0x01000001)at=word(at)==tableType?field(word(at+4),dot+1):0;
    return at?std::make_pair(word(at),word(at)==0x01000001?0:word(at+4)):std::make_pair(0u,0u);
}
void audit_array(FILE* out,Word owner,int count,unsigned side,unsigned role){
    const Word slot=member(owner,TH155_AUDIT_ARRAY_MEMBER);std::vector<Word> ids;auto& children=arrayChildren[owner];
    if(slot && word(slot)!=arrayType){std::fprintf(out,"AUDIT_ERROR array_member_not_array\n");return;}
    if(slot){const Word a=word(slot+4),begin=word(a+0x18),size=word(a+0x1c);
        if(size>256){std::fprintf(out,"AUDIT_ERROR array_member_bound\n");return;}
        for(Word i=0;i<size;++i){Object value=object(begin+8*i);if(value.type==0x08010000)value=object(value.value+0x0c);
            if(value.type==0x01000001){ids.push_back(0);continue;}
            if(value.type!=instanceType){std::fprintf(out,"AUDIT_ERROR array_member_not_actor\n");return;}
            const Word native=word(value.value+0x20);
            if(!native || word(native+0x74)!=instanceType || word(native+0x78)!=value.value){std::fprintf(out,"AUDIT_ERROR array_actor_binding\n");return;}
            auto found=std::find_if(children.begin(),children.end(),[&](const ArrayChild& c){return !c.ended && c.native==native && c.script==value.value;});
            if(found==children.end()){children.push_back({native,value.value,word(native+0x6c),false});ids.push_back(unsigned(children.size()));}
            else ids.push_back(unsigned(found-children.begin())+1);
        }
    }
    std::fprintf(out,"AUDIT_ARRAY %d %u %u %u %u",count,side,role,unsigned(slot!=0),unsigned(ids.size()));
    for(Word id:ids)std::fprintf(out," %u",id);std::fputc('\n',out);
    std::map<Word,std::vector<Word>> groups;const char* fields[]=TH155_AUDIT_ARRAY_FIELDS;
    for(unsigned i=0;i<children.size();++i){auto& tracked=children[i];ScriptStateAudit::ArrayChildState state;
        if(!tracked.ended){auto group=groups.find(tracked.group);
            if(group==groups.end()){std::vector<Word> actors;
                if(tracked.group){const Word begin=word(tracked.group+0x14),end=word(tracked.group+0x18),capacity=word(tracked.group+0x1c),size=word(tracked.group+0x20);
                    if(begin>end || end>capacity || size>(end-begin)/4 || size>4096){std::fprintf(out,"AUDIT_ERROR array_actor_group_bound\n");return;}
                    for(Word j=0;j<size;++j)actors.push_back(word(begin+4*j));
                }
                group=groups.emplace(tracked.group,std::move(actors)).first;
            }
            // Never dereference an old actor after it leaves its owning group.
            const Word n=tracked.native;
            if(std::find(group->second.begin(),group->second.end(),n)!=group->second.end() && word(n+0x78)==tracked.script){
                const Word ctrl=word(n+0x3c);state.attached=1;state.motion=word(ctrl+0x1c);state.take=word(ctrl+0x20);state.key=word(ctrl+0x24);state.x=word(n+0xc);state.y=word(n+0x10);
            }else tracked.ended=true;
        }
        for(unsigned j=0;fields[j];++j){const auto value=state.attached?array_field(tracked.script,fields[j]):std::make_pair(0x01000001u,0u);state.fields.push_back(value);
            if(!ScriptStateAudit::primitive(value.first))std::fprintf(out,"AUDIT_ERROR array_child_field_not_primitive %s\n",fields[j]);}
        ScriptStateAudit::print_array_child(out,count,side,role,i+1,state);
    }
}
#endif
#if defined(TH155_AUDIT_GROUP_MOTION) && TH155_AUDIT_GROUP_MOTION>0
void audit_group(FILE* out,Word owner,Word native,int count,unsigned side,unsigned role){
    if(count<TH155_AUDIT_GROUP_BEGIN || count>TH155_AUDIT_GROUP_END)return;
    const Word vm=word(0x8dace4),battle=vm?table(word(vm+0x34),"battle"):0;
    const Word slot=battle?field(battle,"group_player"):0;
    if(!slot || word(slot)!=instanceType){std::fprintf(out,"AUDIT_ERROR group_missing\n");return;}
    const Word group=word(word(slot+4)+0x20);if(!group){std::fprintf(out,"AUDIT_ERROR group_native_missing\n");return;}
    const Word begin=word(group+0x14),end=word(group+0x18),capacity=word(group+0x1c),size=word(group+0x20);
    if(begin>end || end>capacity || size>(end-begin)/4 || size>4096){std::fprintf(out,"AUDIT_ERROR group_bound\n");return;}
    unsigned index=0;
    for(Word j=0;j<size;++j){const Word n=word(begin+4*j),ctrl=word(n+0x3c);
        if(!ctrl || word(ctrl+0x1c)!=TH155_AUDIT_GROUP_MOTION)continue;
        if(word(n+0x74)!=instanceType){std::fprintf(out,"AUDIT_ERROR group_binding\n");return;}
        const Word script=word(n+0x78),slot=member(script,"owner");if(!slot)continue;Object parent=object(slot);
        if(parent.type==0x08010000)parent=object(parent.value+0x0c);
        if(parent.type!=instanceType || parent.value!=owner)continue;
        std::fprintf(out,"AUDIT_GROUP %d %u %u %u %d %d %d %08x %08x %08x %08x",count,side,role,index++,int(word(ctrl+0x1c)),int(word(ctrl+0x20)),int(word(ctrl+0x24)),word(n+0xc),word(n+0x10),word(n+0x2c),word(n+0x30));
        for(const char* name:{"count","hitCount","cancelCount","flag2"}){
            const Word at=member(script,name);Word type=at?word(at):0,bits=at?word(at+4):0;
            if(!ScriptStateAudit::primitive(type)){type=0xffffffff;bits=0;}else if(type==0x01000001)bits=0;
            std::fprintf(out," %08x:%08x",type,bits);
        }std::fputc('\n',out);
    }
    std::fprintf(out,"AUDIT_GROUP_SIZE %d %u %u %u\n",count,side,role,index);
}
#endif
void audit_actors(FILE* out,int count,Word actors[2][2]){
    for(unsigned side=0;side<2;++side)for(unsigned role=0;role<2;++role){
        const Word instance=word(actors[side][role]+0x78),cls=word(instance+0x1c);auto found=auditSchemas.find(cls);
#ifdef TH155_AUDIT_VALUE_ARRAYS
        audit_value_arrays(out,instance,count,side,role);
#endif
#if defined(TH155_AUDIT_GROUP_MOTION) && TH155_AUDIT_GROUP_MOTION>0
        audit_group(out,instance,actors[side][role],count,side,role);
#endif
#if defined(TH155_AUDIT_ARRAY_WATCH) && TH155_AUDIT_ARRAY_WATCH
        audit_array(out,instance,count,side,role);
#endif
#if defined(TH155_AUDIT_CHILD_MOTION) && TH155_AUDIT_CHILD_MOTION!=0
        const bool eligible=TH155_AUDIT_CHILD_MOTION<0 || int(word(word(actors[side][role]+0x3c)+0x1c))==TH155_AUDIT_CHILD_MOTION;
        const Word parent=eligible?member(instance,TH155_AUDIT_CHILD_MEMBER):0;Object child={0x01000001,0};if(parent)child=object(parent);
        if(child.type==0x08010000)child=object(child.value+0x0c);
        const Word ci=child.type==instanceType?child.value:0;
        std::fprintf(out,"AUDIT_CHILD %d %u %u %u %u",count,side,role,unsigned(eligible),unsigned(ci!=0));
        const char* childNames[]=TH155_AUDIT_CHILD_FIELDS;
        for(unsigned i=0;childNames[i];++i){const Word at=ci?member(ci,childNames[i]):0;std::fprintf(out," %08x:%08x",at?word(at):0x01000001,at?word(at+4):0);}
        std::fputc('\n',out);
        Word present=0,motion=0,take=0,key=0,pose[4]={};
        if(ci){const Word native=word(ci+0x20);
            if(native && word(native+0x74)==instanceType && word(native+0x78)==ci){const Word ctrl=word(native+0x3c);
                if(ctrl){present=1;motion=word(ctrl+0x1c);take=word(ctrl+0x20);key=word(ctrl+0x24);pose[0]=word(native+0xc);pose[1]=word(native+0x10);pose[2]=word(native+0x2c);pose[3]=word(native+0x30);}}}
        std::fprintf(out,"AUDIT_CHILD_POSE %d %u %u %u %u %u %u %08x %08x %08x %08x\n",count,side,role,present,motion,take,key,pose[0],pose[1],pose[2],pose[3]);
        if(ci)for(unsigned i=0;childNames[i];++i){const Word at=member(ci,childNames[i]),type=at?word(at):0;if(type!=integerType && type!=0x01000008 && type!=0x05000004 && type!=0x01000001)std::fprintf(out,"AUDIT_ERROR child_field_not_primitive %s\n",childNames[i]);}
#endif
        if(found==auditSchemas.end()){
            const Word members=word(cls+0x18),nodes=word(members+0x20),size=word(members+0x24);std::vector<ScriptStateAudit::Field> fields;
            for(Word i=0;i<size;++i){const Word at=nodes+20*i,index=word(at+4);
                if(word(at)!=integerType || word(at+8)!=0x08000010 || index>>24!=2)continue;
                const Word name=word(at+12),length=word(name+0x14);ScriptStateAudit::Field f{std::string(reinterpret_cast<const char*>(name+0x1c),length),index&0xffffff};
                const Word tag=word(instance+0x2c+8*f.index);
                if(ScriptStateAudit::adapter_table(f.name,tag)){auditAdapters[cls].push_back(f);std::fprintf(out,"AUDIT_ADAPTER %s %08x\n",f.name.c_str(),tag);}
                else fields.push_back(f);
            }
            ScriptStateAudit::sort(fields);found=auditSchemas.emplace(cls,std::move(fields)).first;ScriptStateAudit::print_schema(out,found->second);
        }
        ScriptStateAudit::Values values(out,count,side,role);
        for(const auto& f:auditAdapters[cls])if(word(instance+0x2c+8*f.index)!=tableType)std::fprintf(out,"AUDIT_ERROR adapter_changed_type %s\n",f.name.c_str());
        for(const auto& f:found->second){const Word slot=instance+0x2c+8*f.index;values.field(f.name,word(slot),word(slot+4));}
        values.print(out,count,side,role,found->second);
    }
}
