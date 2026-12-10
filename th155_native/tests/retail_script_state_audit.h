// Included inside the original observer's private namespace, after its raw-memory helpers.
std::map<Word,std::vector<ScriptStateAudit::Field>> auditSchemas;
std::map<Word,std::vector<ScriptStateAudit::Field>> auditAdapters;
void audit_actors(FILE* out,int count,Word actors[2][2]){
    for(unsigned side=0;side<2;++side)for(unsigned role=0;role<2;++role){
        const Word instance=word(actors[side][role]+0x78),cls=word(instance+0x1c);auto found=auditSchemas.find(cls);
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
