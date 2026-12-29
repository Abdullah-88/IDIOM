/* Record graph expansion. Only closed, ordered schemas are admitted.
 * Strings are immutable literals and integers are captured at construction.
 * Each graph is published as one ordered group after all its workers join. */
typedef struct {char name[64];int type,offset;} Field69;
typedef struct {char name[64];int count,width;Field69 fields[64];} Schema69;
typedef struct {char name[64];int type;bool loan,writable;uint64_t frozen;unsigned values[64];int elements,used;unsigned *packed;size_t capacity;} Value69;
typedef struct {
    Schema69 schemas[136];
    unsigned *nested[4097];int *offsets;size_t storage;int widths[4097];
    Value69 values[128];
    int types,locals,sends;
    char *strings[4097];
    int leaves;char listNames[4097][32];
} Records69;
/* Bound all expansion storage by the compiler source budget. The schema
   mask bounds field paths only, never the number of list elements. */
static void clear101(Records69 *r){
    if(!r)return;
    for(int i=0;i<r->locals;i++)free(r->values[i].packed);
    for(int i=1;i<=r->leaves;i++){free(r->nested[i]);r->nested[i]=NULL;}
    free(r->offsets);r->offsets=NULL;r->storage=0;
}
static bool reserve101(Records69 *r,Value69 *v,size_t want){
    if(v->capacity>=want&&v->packed)return true;
    size_t limit=S1_SOURCE_MAX/sizeof(unsigned),cap=v->capacity?v->capacity:8;
    if(want>limit)return false;
    while(cap<want)cap*=2;
    if(cap-v->capacity>limit-r->storage)return false;
    unsigned *data=realloc(v->packed,cap*sizeof *data);
    if(!data)return false;
    r->storage+=cap-v->capacity;
    v->capacity=cap;v->packed=data;
    return true;
}
static int schema69(Records69 *r,const char *name){
    for(int i=0;i<r->types;i++)if(!strcmp(name,r->schemas[i].name))return i;
    if(!strncmp(name,"list of ",8)){
        for(int i=1;i<r->types;i++)if(i!=3&&!strcmp(name+8,r->schemas[i].name)){
            r->schemas[68+i].width=1;return 68+i;
        }
    }
    return -1;
}
static bool pack85(Records69 *r,const Value69 *xs,unsigned *dest){
    if(!xs||!xs->writable||xs->loan||xs->type<68||r->leaves>=4096)return false;
    unsigned id=*dest=(unsigned)++r->leaves;
    snprintf(r->listNames[id],32,"\"%d\"",xs->elements);
    r->strings[id]=r->listNames[id];r->widths[id]=xs->used;
    if(xs->used){
        if((size_t)xs->used>S1_SOURCE_MAX/sizeof(unsigned)-r->storage)return false;
        r->nested[id]=malloc(xs->used*sizeof(unsigned));
        if(!r->nested[id])return false;
        r->storage+=xs->used;
        memcpy(r->nested[id],xs->packed,xs->used*sizeof(unsigned));
    }
    return true;
}
static Value69 *value69(Records69 *r,const char *name){
    for(int i=0;i<r->locals;i++)if(!strcmp(name,r->values[i].name))return r->values+i;
    return NULL;
}
static bool identifier69(const char *s){
    return dial68_name(s,strlen(s));
}
/* Resolve leaf from parent from owner. Each loan freezes exactly
 * the corresponding contiguous range in the flattened snapshot. */
static Value69 *field81(Records69 *r,char *path,Field69 *field,uint64_t *mask){
    char *parts[65];int count=0;
    for(;;){
        if(count==65)return NULL;
        parts[count++]=path;
        char *next=strstr(path," from ");
        if(!next)break;
        *next=0;path=next+6;
    }
    if(count<2)return NULL;
    Value69 *owner=value69(r,parts[--count]);
    if(!owner)return NULL;
    int type=owner->type,offset=0;
    while(count){
        Schema69 *schema=r->schemas+type;
        char *part=parts[--count];int j=0;
        while(j<schema->count&&strcmp(schema->fields[j].name,part))j++;
        if(j==schema->count)return NULL;
        *field=schema->fields[j];offset+=field->offset;type=field->type;
    }
    field->offset=offset;
    int width=r->schemas[type].width;
    if(width<=0||width+offset>64)return NULL;
    *mask=width==64?UINT64_MAX:((UINT64_C(1)<<width)-1)<<offset;
    return owner;
}
/* One source send can produce many C send sites. Keep every row. */
static int fieldError82;
static int recordRows81[65536],recordCount81,graphOrigin81;
static int recordLine81(int line){
    return line>0&&line<=recordCount81?recordRows81[line-1]:line;
}
#define EMIT81(...) do { \
    if(recordCount81>=65536)return false; \
    recordRows81[recordCount81++]=row81; \
    if(fprintf(out,__VA_ARGS__)<0)return false; \
} while(0)
static bool records69_expand(Records69 *r,char *copy,FILE *out,const char *original){
    size_t offset81=0;int row81=1;

    if(strstr(copy,"r69snapshot")||strchr(copy,'\r'))return false;
    strcpy(r->schemas[0].name,"integer");strcpy(r->schemas[1].name,"string");
    r->schemas[0].width=r->schemas[1].width=1;strcpy(r->schemas[2].name,"boolean");r->schemas[2].width=1;r->schemas[3].width=1;strcpy(r->schemas[3].name,"list of integer");r->types=4;
    char *rest=NULL,*line=strtok_r(copy,"\n",&rest);
    if(!line||strncmp(line,"module ",7))return false;
    EMIT81("%s\n",line);
    int schema=-1,payload=-1,fields_left=0;
    char sink[64]={0};
    Value69 *object=NULL;
    while((line=strtok_r(NULL,"\n",&rest))){
        while(offset81<(size_t)(line-copy))if(original[offset81++]=='\n')row81++;
        if(ftell(out)>(long)S1_SOURCE_MAX)return false;
        char a[64],b[64],c[64],d[64];int n=0;
        if(fields_left){
            Schema69 *t=r->schemas+object->type;
            Field69 *field=t->fields+t->count-fields_left--;
            if(sscanf(line," %63s as %n",a,&n)!=1||!n||strcmp(a,field->name)||!line[n])return false;
            char *v=line+n;
            unsigned *dest=object->values+field->offset;
            if(field->type>=68){
                Value69 *xs=value69(r,v);
                if(!xs||xs->type!=field->type||!pack85(r,xs,dest))return false;
            }else if(field->type==3){
                Value69 *source=value69(r,v);
                if(!source||source->type!=3||source->loan||r->leaves>=4096)return false;
                unsigned id=*dest=(unsigned)++r->leaves;
                snprintf(r->listNames[id],32,"r69snapshot%u",id);
                r->strings[id]=r->listNames[id];
                EMIT81("        create %s of type list of integer set to %s\n",r->strings[id],v);
            }else if(field->type>=4){
                Value69 *nested=value69(r,v);
                if(!nested||nested==object||nested->loan||nested->type!=field->type)return false;
                memcpy(dest,nested->values,sizeof *dest*(size_t)r->schemas[nested->type].width);
            }else{
                if(r->leaves>=4096)return false;
                unsigned id=(unsigned)++r->leaves;
                *dest=id;
                if(field->type==2){
                    if(!strcmp(v,"true"))r->strings[id]="\"true\"";
                    else if(!strcmp(v,"false"))r->strings[id]="\"false\"";
                    else{
                        Value69 *saved=value69(r,v);
                        if(!saved||saved->loan||saved->type!=2||!saved->values[0])return false;
                        r->strings[id]=r->strings[saved->values[0]];
                    }
                }else if(field->type==1){
                    if(!strncmp(v,"argument at index ",18)){
                        size_t digits=strspn(v+18,"0123456789");
                        if(!digits||digits>8||v[18+digits])return false;
                        r->strings[id]=v;
                    }else if(*v=='"'){
                        size_t len=strlen(v);
                        if(len<2||v[len-1]!='"'||strcspn(v+1,"\"\\{}")!=len-2)return false;
                        r->strings[id]=v;
                    }else{
                        Value69 *saved=value69(r,v);
                        if(!saved||saved->type!=1||saved->loan||!saved->values[0])return false;
                        r->strings[id]=r->strings[saved->values[0]];
                    }
                }else{
                    if(strspn(v,"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_ ")!=strlen(v))return false;
                    EMIT81("        create r69snapshot%u of type integer set to %s\n",id,v);
                }
            }
            continue;
        }
        if(!strncmp(line,"    blueprint ",14)){
            if(payload!=-1||r->types==68||(schema>=0&&!r->schemas[schema].width))return false;
            if(sscanf(line," blueprint %63s defines%n",a,&n)!=1||!n||line[n]||
               !identifier69(a)||!isupper((unsigned char)*a)||schema69(r,a)>=0)return false;
            schema=r->types++;
            strcpy(r->schemas[schema].name,a);
            continue;
        }
        if(!strncmp(line,"        property ",17)){
            if(payload!=-1||schema<0||sscanf(line," property %63s of type %63[^\n]%n",a,b,&n)!=2||
               !n||line[n]||!identifier69(a))return false;
            Schema69 *t=r->schemas+schema;
            int type=schema69(r,b);
            if(type<0||(type>=schema&&type<68)||t->count==64||t->width+r->schemas[type].width>64)return false;
            for(int j=0;j<t->count;j++)if(!strcmp(t->fields[j].name,a))return false;
            Field69 *f=t->fields+t->count++;
            strcpy(f->name,a);f->type=type;f->offset=t->width;t->width+=r->schemas[type].width;
            continue;
        }
        if(!strcmp(line,"    routine main of type action implements")){
            if(payload<3||!r->sends)return false;
            line=strtok_r(NULL,"\n",&rest);
            if(!line||sscanf(line," graph of %63s%n",a,&n)!=1||!n||(line[n]&&strcmp(line+n," interleaved")&&strcmp(line+n," for each argument")&&strcmp(line+n," for each argument by dependency"))||
               schema69(r,a)!=payload)return false;
            graphOrigin81=row81+1;
            for(size_t i=(size_t)(line-copy);original[i]&&i<(size_t)(rest-copy);i++)
                if(original[i]=='\n')graphOrigin81++;
            EMIT81("    routine main of type action implements\n        graph of string%s\n%s",line+n,rest);
            return true;
        }
        if(!strncmp(line,"    routine ",12)){
            if(payload>=0&&!r->sends)return false;
            if(sscanf(line," routine %63s of type action taking %63s of type channel of %63s implements%n",a,b,c,&n)!=3||
               !n||line[n]||!identifier69(a)||!identifier69(b))return false;
            int type=schema69(r,c);
            if(type<3||!r->schemas[type].width||(payload>=0&&type!=payload))return false;
            clear101(r);payload=type;r->locals=0;r->sends=0;r->leaves=0;strcpy(sink,b);
            memset(r->strings,0,sizeof r->strings);memset(r->widths,0,sizeof r->widths);
            EMIT81("    routine %s of type action taking %s of type channel of string implements\n",a,b);
            continue;
        }
        if(payload<3||strncmp(line,"        ",8))return false;
        const char *condition="        if number of arguments ";
        if(!strncmp(line,condition,strlen(condition))){
            const char *guard=line+strlen(condition);
            const char *ops[]={"is ","greater than ","less than ","at least ","at most "};
            bool valid=false;
            for(int k=0;k<5;k++){
                if(strncmp(guard,ops[k],strlen(ops[k])))continue;
                const char *num=guard+strlen(ops[k]);
                size_t digits=strspn(num,"0123456789");
                if(digits&&digits<=9&&!strcmp(num+digits," then"))valid=true;
            }
            char *fault=strtok_r(NULL,"\n",&rest);
            const char *prefix="            raise TaskFailure taking \"";
            if(!valid||!fault||strncmp(fault,prefix,strlen(prefix)))return false;
            char *msg=fault+strlen(prefix);
            if(!*msg||strcmp(msg+strcspn(msg,"\"\\{}"),"\""))return false;
            EMIT81("%s\n",line);
            while(offset81<(size_t)(fault-copy))if(original[offset81++]=='\n')row81++;
            EMIT81("%s\n",fault);
            continue;
        }
        if(!strncmp(line+8,"append all items from ",22)){
            if(sscanf(line," append all items from %63s into %63s%n",a,b,&n)!=2||!n||line[n])return false;
            Value69 *from=value69(r,a),*to=value69(r,b);
            if(!from||!to||from->loan||to->loan||!to->writable||from->type<68||
               from->type!=to->type||!reserve101(r,to,to->used+from->used))return false;
            memmove(to->packed+to->used,from->packed,from->used*sizeof(unsigned));
            to->used+=from->used;to->elements+=from->elements;
            continue;
        }
        if(!strncmp(line+8,"append ",7)){
            char *into=strstr(line+15," into ");
            if(!into)return false;
            Value69 *xs=value69(r,into+6);
            if(!xs||!xs->writable)return false;
            if(xs->type==69||xs->type==70){
                char *expr=line+15;
                *into=0;
                if(!reserve101(r,xs,xs->used+1)||r->leaves>=4096)return false;
                Value69 *named=value69(r,expr);
                if(named){
                    if(named->type!=xs->type-68||named->loan||!named->values[0])return false;
                    xs->packed[xs->used++]=named->values[0];
                }else{
                    if(xs->type==70){
                        if(!strcmp(expr,"true"))expr="\"true\"";
                        else if(!strcmp(expr,"false"))expr="\"false\"";
                        else return false;
                    }else if(!strncmp(expr,"argument at index ",18)){
                        size_t digits=strspn(expr+18,"0123456789");
                        if(!digits||digits>8||expr[18+digits])return false;
                    }else{
                        size_t len=strlen(expr);
                        if(len<2||*expr!='"'||expr[len-1]!='"'||strcspn(expr+1,"\"\\{}")!=len-2)return false;
                    }
                    r->strings[++r->leaves]=expr;
                    xs->packed[xs->used++]=(unsigned)r->leaves;
                }
                xs->elements++;continue;
            }
            if(xs->type>=68){
                if(sscanf(line," append %63s into %63s%n",a,b,&n)!=2||!n||line[n])return false;
                Value69 *item=value69(r,a);
                if(!item||item->loan||item->type!=xs->type-68)return false;
                for(int j=0;j<r->schemas[item->type].width;j++){
                    unsigned id=item->values[j];
                    if(!id||!reserve101(r,xs,xs->used+1+r->widths[id]))return false;
                    xs->packed[xs->used++]=id;
                    if(r->widths[id])memcpy(xs->packed+xs->used,r->nested[id],r->widths[id]*sizeof(unsigned));
                    xs->used+=r->widths[id];
                }
                xs->elements++;continue;
            }
            if(xs->type!=3)return false;
            EMIT81("%s\n",line);continue;
        }
        if(!strncmp(line+8,"send all items from ",20)){
            bool reverse96=!strncmp(line+28,"reverse of ",11);
            if(sscanf(line,reverse96?" send all items from reverse of %63s into %63s%n":" send all items from %63s into %63s%n",a,b,&n)!=2||!n||line[n]||strcmp(b,sink)||payload<4||payload>=68)return false;
            Value69 *xs=value69(r,a);
            if(!xs||xs->loan||xs->type!=68+payload||xs->frozen)return false;
            if(xs->elements<0||xs->elements>xs->used)return false;
            free(r->offsets);
            int *offsets96=r->offsets=calloc((size_t)xs->elements+1,sizeof(int));
            if(!offsets96)return false;
            int cursor96=0;
            for(int k=0;k<xs->elements;k++){
                for(int field=0;field<r->schemas[payload].width;field++){
                    if(cursor96>=xs->used)return false;
                    unsigned root=xs->packed[cursor96];
                    if(!root||root>4096)return false;
                    cursor96+=1+r->widths[root];
                }
                offsets96[k+1]=cursor96;
            }
            if(cursor96!=xs->used)return false;
            for(int item=0;item<xs->elements;item++){
                int pos=reverse96?xs->elements-1-item:item;
                for(int k=offsets96[pos];k<offsets96[pos+1];k++){
                unsigned id=xs->packed[k];
                if(!id||id>4096)return false;
                r->sends++;
                if(r->strings[id])EMIT81("        send %s into %s\n",r->strings[id],sink);
                else EMIT81("        send text of integer r69snapshot%u into %s\n",id,sink);
            }
            }
            continue;
        }
        if(!strncmp(line+8,"send ",5)){
            if(sscanf(line," send %63s into %63s%n",a,b,&n)!=2||!n||line[n]||strcmp(b,sink))return false;
            Value69 *v=value69(r,a);
            if(!v||v->loan||v->type!=payload)return false;
            for(int j=0;j<r->schemas[payload].width;j++){
                unsigned root=v->values[j];
                if(!root)return false;
                for(int z=-1;z<r->widths[root];z++){
                    unsigned id=z<0?root:r->nested[root][z];
                    if(!id)return false;
                    r->sends++;
                if(r->strings[id])EMIT81("        send %s into %s\n",r->strings[id],sink);
                    else EMIT81("        send text of integer r69snapshot%u into %s\n",id,sink);
                }
            }
            continue;
        }
        if(!strncmp(line+8,"set ",4)){
            char *sep=strstr(line+12," to ");
            if(sep&&strstr(line+12," from ")&&strstr(line+12," from ")<sep){
                *sep=0;n=(int)(sep-line)+4;
                Field69 field;uint64_t mask;
                Value69 *owner=field81(r,line+12,&field,&mask);
                if(!owner||!owner->writable||owner->loan)return false;
                if(owner->frozen&mask){fieldError82=row81;return false;}
                unsigned *dest=owner->values+field.offset;
                const char *rhs=line+n;
                if(!*rhs)return false;
                if(field.type>=68){
                    Value69 *xs=value69(r,rhs);
                    if(!xs||xs->type!=field.type||!pack85(r,xs,dest))return false;
                    continue;
                }
                if(field.type==3){
                    Value69 *xs=value69(r,rhs);
                    if(!xs||xs->type!=3||xs->loan||r->leaves>=4096)return false;
                    unsigned id=*dest=(unsigned)++r->leaves;
                    snprintf(r->listNames[id],32,"r69snapshot%u",id);
                    r->strings[id]=r->listNames[id];
                    EMIT81("        create %s of type list of integer set to %s\n",r->strings[id],rhs);
                    continue;
                }
                if(field.type==0){
                    if(r->leaves>=4096||strspn(rhs,"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_ ")!=strlen(rhs))return false;
                    *dest=(unsigned)++r->leaves;
                    EMIT81("        create r69snapshot%u of type integer set to %s\n",*dest,rhs);
                }else{
                    Value69 *from=value69(r,rhs);
                    if(!from||from->loan||from->type!=field.type)return false;
                    memcpy(dest,from->values,(size_t)r->schemas[field.type].width*sizeof(unsigned));
                }
                continue;
            }
            n=0;
            if(sscanf(line," set %63s to %n",a,&n)!=1||!n)return false;
            Value69 *target=value69(r,a);
            if(!target||target->type==3||target->type>=68)return false;
            if(target->type>=3){
                Value69 *from=value69(r,line+n);
                if(!target->writable||target->frozen||target->loan||!from||
                   from->type!=target->type||from->loan)return false;
                if(from!=target)memcpy(target->values,from->values,
                        sizeof(unsigned)*(size_t)r->schemas[target->type].width);
                continue;
            }
            EMIT81("%s\n",line);continue;
        }
        bool mut=!strncmp(line+8,"create mutable ",15);
        if(sscanf(line,mut?" create mutable %63s of type %n":" create %63s of type %n",a,&n)!=1||
           !n||!identifier69(a)||!strcmp(a,sink)||value69(r,a)||r->locals==128)return false;
        Value69 *v=r->values+r->locals++;
        memset(v,0,sizeof *v);if(!reserve101(r,v,0))return false;strcpy(v->name,a);
        char *spec=line+n;n=0;
        bool borrow=!strncmp(spec,"borrowed ",9);
        if(borrow)spec+=9;
        char other94[64];
        if(mut&&!borrow&&sscanf(spec,"list of %63s set to %63s joined with %63s%n",b,c,other94,&n)==3&&n&&!spec[n]){
            int type=schema69(r,b);
            Value69 *left=value69(r,c),*right=value69(r,other94);
            if(type<1||type==3||type>=68||!left||!right||left==v||right==v||left->loan||right->loan||
               left->type!=68+type||right->type!=left->type||!reserve101(r,v,left->used+right->used))return false;
            v->type=left->type;v->writable=true;
            v->used=left->used+right->used;v->elements=left->elements+right->elements;
            memcpy(v->packed,left->packed,left->used*sizeof(unsigned));
            memcpy(v->packed+left->used,right->packed,right->used*sizeof(unsigned));
            continue;
        }
        n=0;
        char from91[4],count91[4];
        bool reversed92=mut&&!borrow&&sscanf(spec,"list of %63s set to reverse of %63s%n",b,c,&n)==2&&n&&!spec[n];
        n=0;
        bool range93=mut&&!borrow&&sscanf(spec,"list of %63s set to reverse of slice of %63s from index %3[0-9] taking %3[0-9] items%n",b,c,from91,count91,&n)==4&&n&&!spec[n];
        n=0;
        if(range93||reversed92||(mut&&!borrow&&sscanf(spec,"list of %63s set to slice of %63s from index %3[0-9] taking %3[0-9] items%n",b,c,from91,count91,&n)==4&&n&&!spec[n])){
            int type=schema69(r,b),begin=reversed92?0:atoi(from91),count=reversed92?0:atoi(count91);
            Value69 *xs=value69(r,c);
            if(type<1||type==3||type>=68||!xs||xs==v||xs->type!=68+type||
               xs->loan||begin+count>xs->elements)return false;
            if(reversed92)count=xs->elements;
            reversed92=reversed92||range93;
            v->type=xs->type;v->writable=true;v->elements=count;
            int at=0;
            for(int item=0;item<begin+count;item++){
                int start=at;
                for(int j=0;j<r->schemas[type].width;j++){
                    if(at>=xs->used)return false;
                    unsigned id=xs->packed[at++];
                    if(!id||id>4096)return false;
                    at+=r->widths[id];
                    if(at>xs->used)return false;
                }
                if(item>=begin){
                    if(!reserve101(r,v,v->used+at-start))return false;
                    if(reversed92)memmove(v->packed+(at-start),v->packed,v->used*sizeof(unsigned));
                    memcpy(v->packed+(reversed92?0:v->used),xs->packed+start,(at-start)*sizeof(unsigned));
                    v->used+=at-start;
                }
            }
            continue;
        }
        n=0;
        /* Skip whole nested snapshots, retaining the immutable leaf IDs. */
        if(mut&&!borrow&&sscanf(spec,"list of %63s set to %n",b,&n)==1&&n&&
           !strncmp(spec,"list of ",8)&&strstr(spec+n," from ")&&strncmp(spec+n,"empty list of ",14)){
            int element=schema69(r,b);
            if(element<1||element>=68||element==3)return false;
            Field69 field={0};uint64_t mask=0;
            Value69 *owner=field81(r,spec+n,&field,&mask);
            if(!owner||owner==v||owner->loan||(owner->frozen&mask)||field.type!=68+element)return false;
            unsigned id=owner->values[field.offset];
            if(!id||id>4096||!r->strings[id]||!reserve101(r,v,r->widths[id]))return false;
            v->type=field.type;v->writable=true;
            v->elements=atoi(r->strings[id]+1);
            v->used=r->widths[id];
            if(v->used)memcpy(v->packed,r->nested[id],v->used*sizeof(unsigned));
            continue;
        }
        n=0;
        char ordinal[4];
        if(!borrow&&sscanf(spec,"%63s set to item at index %3[0-9] in %63s%n",b,ordinal,c,&n)==3&&n&&!spec[n]){
            int type=schema69(r,b),index=atoi(ordinal);
            Value69 *xs=value69(r,c);
            if(type<1||type==3||type>=68||!xs||xs->type!=68+type||
               xs->loan||index>=xs->elements||(mut&&type<4))return false;
            v->type=type;v->writable=mut;
            int at=0;
            for(int i=0;i<=index;i++){
                for(int j=0;j<r->schemas[type].width;j++){
                    if(at>=xs->used)return false;
                    unsigned id=xs->packed[at++];
                    if(!id||id>4096)return false;
                    v->values[j]=id;
                    at+=r->widths[id];
                    if(at>xs->used)return false;
                }
            }
            continue;
        }
        n=0;
        if(mut&&!borrow&&!strcmp(spec,"list of integer set to empty list of integer")){
            v->type=3;v->writable=true;EMIT81("%s\n",line);continue;
        }
        if(mut&&!borrow&&!strncmp(spec,"list of ",8)){
            if(sscanf(spec,"list of %63s set to empty list of %63s%n",b,c,&n)!=2||!n||spec[n]||strcmp(b,c))return false;
            int element=schema69(r,b);
            if(element<1||element==3||element>=68||!r->schemas[element].width)return false;
            v->type=68+element;v->writable=true;continue;
        }
        if(sscanf(spec,"%63s set to build %63s providing%n",b,c,&n)==2&&n&&!spec[n]){
            int type=schema69(r,b);
            if(borrow||type<3||strcmp(b,c)||!r->schemas[type].count)return false;
            v->type=type;v->writable=mut;object=v;fields_left=r->schemas[type].count;
            continue;
        }
        n=0;
        if(sscanf(spec,"%63s set to %n",b,&n)==1&&n&&strstr(spec+n," from ")&&!strchr(spec+n,'"')){
            Field69 f;uint64_t mask;
            Value69 *parent=field81(r,spec+n,&f,&mask);
            if(!parent||parent==v||mut)return false;
            if(f.type!=schema69(r,b))return false;
            v->type=f.type;v->loan=borrow;
            if(borrow)parent->frozen|=mask;
            /* Field copies contain immutable leaf identities anchored at
               construction. A loan cannot be republished as a whole object. */
            if(borrow||(f.type>=3&&!parent->loan)||((f.type==1||f.type==2)&&!borrow))
                memcpy(v->values,parent->values+f.offset,(size_t)r->schemas[f.type].width*sizeof(unsigned));
            else if(!borrow&&f.type==0)
                EMIT81("        create %s of type integer set to r69snapshot%u\n",a,parent->values[f.offset]);
            else return false;
            continue;
        }
        n=0;
        if(sscanf(spec,"%63s set to %63s%n",b,c,&n)==2&&n&&!spec[n]&&schema69(r,b)>=3){
            Value69 *prior=value69(r,c);
            if(!prior||prior==v||prior->loan||borrow||prior->type!=schema69(r,b))return false;
            v->type=prior->type;
            v->writable=mut;
            memcpy(v->values,prior->values,sizeof(unsigned)*(size_t)r->schemas[v->type].width);
            continue;
        }
        if(!mut&&!borrow&&!strncmp(spec,"boolean set to ",15)){
            const char *flag=spec+15;
            v->type=2;
            if(!strcmp(flag,"true")||!strcmp(flag,"false")){
                if(r->leaves>=4096)return false;
                v->values[0]=(unsigned)++r->leaves;
                r->strings[v->values[0]]=(*flag=='t')?"\"true\"":"\"false\"";
            }else{
                Value69 *prior=value69(r,flag);
                if(!prior||prior==v||prior->type!=2||prior->loan||!prior->values[0])return false;
                v->values[0]=prior->values[0];
            }
            continue;
        }
        if(!mut&&!borrow&&!strncmp(spec,"string set to ",14)){
            char *text=spec+14;
            if(*text=='"'){
                size_t len=strlen(text);
                if(r->leaves>=4096||len<2||text[len-1]!='"'||strcspn(text+1,"\"\\{}")!=len-2)return false;
                v->values[0]=(unsigned)++r->leaves;
                r->strings[v->values[0]]=text;
            }else{
                Value69 *prior=value69(r,text);
                if(!prior||prior==v||prior->type!=1||prior->loan||!prior->values[0])return false;
                v->values[0]=prior->values[0];
            }
            v->type=1;
            continue;
        }
        if(borrow||strncmp(spec,"integer set to ",15))return false;
        EMIT81("%s\n",line);
    }
    return false;
}
#undef EMIT81
static char *records69_source(const char *src){
    Records69 *r=calloc(1,sizeof *r);
    char *copy=strdup(src),*raw=NULL;size_t len=0;
    FILE *out=open_memstream(&raw,&len);
    bool ok=r&&copy&&out&&records69_expand(r,copy,out,src);
    if(out&&fclose(out))ok=false;
    clear101(r);free(r);free(copy);
    if(!ok||len>S1_SOURCE_MAX){free(raw);return NULL;}
    return raw;
}
