/* Literal argv entries are separate strings. Emit octal bytes to prevent
 * source characters from becoming C escapes or trigraphs. */
static bool arguments79(FILE *out,int slot,const char *path,const char *tail){
    bool capture=!strncmp(tail," capturing output",17);
    if(capture)tail+=17;
    bool interactive=capture&&!strncmp(tail," with interactive input",23);
    if(interactive)tail+=23;
    int input=-1;
    const char *prefix=" with input argument at index ";
    if(!interactive&&capture&&!strncmp(tail,prefix,strlen(prefix))){
        tail+=strlen(prefix);
        size_t digits=strspn(tail,"0123456789");
        if(!digits||digits>8)return false;
        input=atoi(tail);tail+=digits;
    }
    fprintf(out,"{const char *args[]={\"%s\"",path);
    unsigned count=1;
    while(*tail){
        const char *sep=count==1?" taking ":" and ";
        if(strncmp(tail,sep,strlen(sep))||count==33)return false;
        tail+=strlen(sep);
        if(!strncmp(tail,"argument at index ",18)){
            tail+=18;
            size_t len=strspn(tail,"0123456789");
            if(!len||len>8)return false;
            fprintf(out,",argument80(%d)",atoi(tail));tail+=len;count++;
            continue;
        }
        if(*tail++!='"')return false;
        fputs(",\"",out);
        size_t len=0;
        while(*tail!='"'){
            unsigned char byte=(unsigned char)*tail++;
            if(byte<32||byte=='\\'||++len>4096)return false;
            fprintf(out,"\\%03o",(unsigned)byte);
        }
        fputc('"',out);count++;tail++;
    }
    fprintf(out,"};children78[%d]=",slot);
    if(input>=0)fprintf(out,"capture81(%d,argument80(%d),false,",slot,input);
    else if(capture)fprintf(out,"capture81(%d,NULL,%s,",slot,interactive?"true":"false");
    else fputs("idiom_process_start_scoped(",out);
    fprintf(out,"(idiom_list_str){args,%u,%u});}\n",count,count);
    return true;
}
/* Both normal and recovery paths must reach the join with zero live
 * handles. Each branch has its own name table and validated transition list. */
static bool trace80(char *events,int len,char *trace){
    events[len]=0;
    idiom_gc_root_node *mark=idiom_gc_root_mark();
    const char *encoded=platform_managed_source(events);
    idiom_gc_root(&encoded,idiom_gc_trace_string);
    bool accepted=idiom_r_r78_handles(encoded);
    idiom_gc_root_restore(mark);
    if(!accepted)return false;
    int n=0;
    for(int i=0;i<len;i++){
        if(events[i]=='\\')trace[n++]='\\';
        trace[n++]=events[i];
    }
    trace[n]=0;
    return true;
}
/* Canonical single-action request blocks. D/P declare a typed slot,
 * d/p terminate one. IDIOM decides all lifetime transitions. */
static char *requests78_compile(const char *source,bool report){
    r76_diag[0]=0;
    int results=0;char binary[32][64];
    int streamState[32]={0},addressesCount=0;
    char live85[33]={0};
    char addresses82[32][64];
    char names[32][64],events[129],id[64],arg[256],port[6];
    int count=0,len=0,line=0,phase=0,groups=0,total=0;
    char traces[128][257];int widths[128],attempts=0;bool recovery[128]={false};
    char *buf=strdup(source),*cursor=buf,*s,*output=NULL;
    size_t size=0;
    FILE *out=open_memstream(&output,&size);
    bool valid=false;
    if(!buf||!out)goto done;
    int main92=0,funcCount=0,arity[32];char funcs[32][64];
    char channels101[32][64],bindings101[32][64];int queues101=0,bound101=0;
    if(strstr(source," of type channel of integer "))fputs("#define IDIOM_INBOX101 1\n",out);
    fputs("#include \"idiom_async78.h\"\n",out);
    while(cursor){
        s=cursor;
        cursor=strchr(s,'\n');
        if(cursor)*cursor++=0;
        line++;
        if(!*s&&line>3)continue;
        int end=0;
        if(line==1){
            if(sscanf(s,"module %63s contains%n",id,&end)!=1||!end||s[end]||!identifier69(id))goto done;
            continue;
        }
        if(!main92){
            if(!strcmp(s,"    routine main of type action implements")){
                main92=line;fputs("int main(int argc,char **argv){\nidiom_set_arguments(argc,argv);\nidiom_issue_push();\nif(!setjmp(*idiom_issue_env())){\n",out);
                continue;
            }
            char left[64],right[64],one[64],two[64],start[9],width[9];
            if(funcCount>=32||!cursor||strncmp(s,"    routine ",12))goto done;
            int argc92=2;
            if(sscanf(s,"    routine %63s of type calculation taking %63s of type borrowed ByteBuffer and %63s of type borrowed ByteBuffer giving back ByteBuffer implements%n",id,left,right,&end)!=3||!end||s[end]){
                end=0;argc92=1;
                if(sscanf(s,"    routine %63s of type calculation taking %63s of type borrowed ByteBuffer giving back ByteBuffer implements%n",id,left,&end)!=2||!end||s[end])goto done;
            }
            if(!identifier69(id)||!strcmp(id,"main")||!identifier69(left)||(argc92==2&&(!identifier69(right)||!strcmp(left,right))))goto done;
            for(int j=0;j<funcCount;j++)if(!strcmp(funcs[j],id))goto done;
            strcpy(funcs[funcCount],id);arity[funcCount]=argc92;
            s=cursor;cursor=strchr(s,'\n');if(cursor)*cursor++=0;line++;end=0;
            if(strncmp(s,"        give back ",18))goto done;
            char operation96[24];
            if(argc92==2&&sscanf(s,"        give back %63s %23[a-z ]",one,operation96)==2&&
               (!strncmp(operation96,"exclusive or ",13)||!strncmp(operation96,"bitwise and ",12)||!strncmp(operation96,"bitwise or ",11))){
                const char *oper=!strncmp(operation96,"exclusive or ",13)?"exclusive or":!strncmp(operation96,"bitwise and ",12)?"bitwise and":"bitwise or";
                char expected[200];
                snprintf(expected,sizeof expected,"        give back %s %s %s",left,oper,right);
                if(strcmp(expected,s))goto done;
                fprintf(out,"static struct result90 calc92_%d(struct result90 a,struct result90 b){if(a.size!=b.size)idiom_issue_raise(\"ProcessFailure\",\"unequal buffer lengths\");struct result90 r=piece92(a,(struct result90){0},0,a.size);for(size_t i=0;i<a.size;i++)r.bytes[i]%c=b.bytes[i];return r;}\n",funcCount,*oper=='e'?'^':oper[8]=='a'?'&':'|');
            }else if(argc92==2&&sscanf(s,"        give back slice of %63s from index %8[0-9] taking %8[0-9] bytes joined with %63s%n",one,start,width,two,&end)==4&&end&&!s[end]){
                if((strcmp(one,left)&&strcmp(one,right))||(strcmp(two,left)&&strcmp(two,right)))goto done;
                fprintf(out,"static struct result90 calc92_%d(struct result90 a,struct result90 b){(void)a;(void)b;return piece92(%s,%s,%d,%d);}\n",funcCount,strcmp(one,left)?"b":"a",strcmp(two,left)?"b":"a",atoi(start),atoi(width));
            }else if(argc92==1&&!strncmp(s+18,"reverse of ",11)){
                if(strcmp(s+29,left))goto done;
                fprintf(out,"static struct result90 calc92_%d(struct result90 a){struct result90 r=piece92(a,(struct result90){0},0,a.size);for(size_t i=0;i<a.size;i++)r.bytes[i]=a.bytes[a.size-1-i];return r;}\n",funcCount);
            }else if(argc92==2){
                end=0;
                if(sscanf(s,"        give back %63s joined with %63s%n",one,two,&end)!=2||!end||s[end]||
                   (strcmp(one,left)&&strcmp(one,right))||(strcmp(two,left)&&strcmp(two,right)))goto done;
                fprintf(out,"static struct result90 calc92_%d(struct result90 a,struct result90 b){(void)a;(void)b;return piece92(%s,%s,0,%s.size);}\n",funcCount,strcmp(one,left)?"b":"a",strcmp(two,left)?"b":"a",strcmp(one,left)?"b":"a");
            }else{
                if(sscanf(s,"        give back slice of %63s from index %8[0-9] taking %8[0-9] bytes%n",one,start,width,&end)!=3||!end||s[end]||strcmp(one,left))goto done;
                fprintf(out,"static struct result90 calc92_%d(struct result90 a){return piece92(a,(struct result90){0},%d,%d);}\n",funcCount,atoi(start),atoi(width));
            }
            funcCount++;continue;
        }
        if(line==main92+1){if(strcmp(s,"        attempt"))goto done;continue;}
        if(!strcmp(s,"        attempt")){
            if(phase!=2||attempts>=64)goto done;
            if(len){
                if(!trace80(events,len,traces[groups]))goto done;
                recovery[groups]=true;widths[groups++]=count;total+=count;
            }
            fprintf(out,"clear90();idiom_issue_pop();\n}\nidiom_issue_push();\nif(!setjmp(*idiom_issue_env())){\n");
            queues101=bound101=0;phase=0;count=0;len=0;addressesCount=0;results=0;memset(streamState,0,sizeof streamState);
            continue;
        }
        if(!strcmp(s,"        recover taking failure of type AsyncFailure then")){
            if(phase||attempts>=64||!trace80(events,len,traces[groups]))goto done;
            attempts++;widths[groups++]=count;total+=count;
            queues101=bound101=0;phase=1;count=0;len=0;addressesCount=0;results=0;memset(streamState,0,sizeof streamState);
            fputs("clear90();idiom_issue_pop();\n}else{\nrelease78();\nconst char *failure=idiom_issue_take(\"ProcessFailure\"); (void)failure;\n"
                  "idiom_issue_push();\nif(setjmp(*idiom_issue_env())){release78();fputs(idiom_issue_take(\"ProcessFailure\"),stderr);"
                  "fputc(10,stderr);idiom_cleanup();return 1;}\n",out);
            continue;
        }
        if(strncmp(s,"            ",12)||s[12]==' ')goto done;
        s+=12;
        fprintf(out,"#line %d \"source.idiom\"\n",line);
        if(phase&&(!strcmp(s,"show failure")||!strcmp(s,"show message from failure"))){
            fputs("puts(failure);fflush(stdout);\n",out);phase=2;continue;
        }
        if(!strncmp(s,"show \"",6)){
            if(sscanf(s,"show \"%255[a-zA-Z0-9 ._-]\"%n",arg,&end)!=1||!end||s[end])goto done;
            fprintf(out,"puts(\"%s\");fflush(stdout);\n",arg);
            if(phase)phase=2;
            continue;
        }
        char q101[64],dest101[64],number101[9];int used101=0;
        if(sscanf(s,"create %63s of type %n",dest101,&used101)==1&&used101){
            for(int k=0;k<queues101;k++)if(!strcmp(dest101,channels101[k]))goto done;
            for(int k=0;k<bound101;k++)if(!strcmp(dest101,bindings101[k]))goto done;
        }
        used101=0;
        if(sscanf(s,"create %63s of type channel of integer set to %8[0-9]%n",q101,number101,&used101)==2&&used101){
            if(phase||s[used101]||!atoi(number101)||queues101>=32||!identifier69(q101)||!strcmp(q101,"failure"))goto done;
            for(int j=0;j<count;j++)if(!strcmp(q101,names[j]))goto done;
            for(int j=0;j<results;j++)if(!strcmp(q101,binary[j]))goto done;
            for(int j=0;j<addressesCount;j++)if(!strcmp(q101,addresses82[j]))goto done;
            strcpy(channels101[queues101++],q101);
            fprintf(out,"open101(%d);\n",atoi(number101));continue;
        }
        if(queues101){
            int op=0;used101=0;
            int choices102[32],arity102=0;
            if(!strncmp(s,"receive from any of ",20)){used101=20;op=4;}
            else if(sscanf(s,"create %63s of type integer set to receive from any of %n",dest101,&used101)==1&&used101)op=5;
            if(op){
                if(phase)goto done;
                const char *next=s+used101;
                for(;;){
                    int k=0,span=0;
                    if(sscanf(next,"%63s%n",q101,&span)!=1||!span)goto done;
                    while(k<queues101&&strcmp(channels101[k],q101))k++;
                    if(k==queues101||arity102>=32)goto done;
                    for(int j=0;j<arity102;j++)if(choices102[j]==k)goto done;
                    choices102[arity102++]=k;
                    next+=span;
                    if(!*next)break;
                    if(strncmp(next," and ",5))goto done;
                    next+=5;
                }
                if(arity102<2)goto done;
            }else
            if(sscanf(s,"send %8[0-9] into %63s%n",number101,q101,&used101)==2&&used101)op=1;
            else if(sscanf(s,"receive from %63s%n",q101,&used101)==1&&used101)op=2;
            else if(sscanf(s,"create %63s of type integer set to receive from %63s%n",dest101,q101,&used101)==2&&used101)op=3;
            if(op){
                int k=0;while(k<queues101&&strcmp(channels101[k],q101))k++;
                if(op<4&&(k==queues101||s[used101]))goto done;
                if(op>=4){
                    if(op==5)fprintf(out,"int got101_%d=",bound101);
                    else fputs("(void)",out);
                    fputs("receive_any102((int[]){",out);
                    for(int j=0;j<arity102;j++)fprintf(out,"%d,",choices102[j]);
                    fprintf(out,"},%d);\n",arity102);
                    if(op==4)continue;
                }
                if(op==1)fprintf(out,"send101(%d,%d);\n",k,atoi(number101));
                else if(op==2)fprintf(out,"(void)receive101(%d);\n",k);
                else{
                    if(bound101>=32||!identifier69(dest101)||!strcmp(dest101,"failure"))goto done;
                    for(int j=0;j<count;j++)if(!strcmp(dest101,names[j]))goto done;
                    for(int j=0;j<results;j++)if(!strcmp(dest101,binary[j]))goto done;
                    for(int j=0;j<addressesCount;j++)if(!strcmp(dest101,addresses82[j]))goto done;
                    if(op==3)fprintf(out,"int got101_%d=receive101(%d);(void)got101_%d;\n",bound101,k,bound101);
                    strcpy(bindings101[bound101++],dest101);
                }
                continue;
            }
            if(!strncmp(s,"show ",5)){
                int k=0;while(k<bound101&&strcmp(bindings101[k],s+5))k++;
                if(k<bound101){fprintf(out,"printf(\"%%d\\n\",got101_%d);\n",k);continue;}
            }
        }
        char handle[64],index82[9];
        if(!strncmp(s,"create ",7)&&sscanf(s,"create %63s",id)==1)
            for(int j=0;j<results;j++)if(!strcmp(id,binary[j]))goto done;
        char rhs91[64],start91[9],width91[9];
        char callee92[64];
        if(sscanf(s,"create %63s of type ByteBuffer set to %63s taking %63s%n",id,callee92,handle,&end)==3&&end){
            int idx=0;while(idx<funcCount&&strcmp(funcs[idx],callee92))idx++;
            if(idx==funcCount||results>=32||!identifier69(id)||!strcmp(id,"failure"))goto done;
            for(int j=0;j<count;j++)if(!strcmp(id,names[j]))goto done;
            for(int j=0;j<addressesCount;j++)if(!strcmp(id,addresses82[j]))goto done;
            int a=0;while(a<results&&strcmp(binary[a],handle))a++;
            if(a==results)goto done;
            if(arity[idx]==1){
                if(s[end])goto done;
                fprintf(out,"results90[%d]=calc92_%d(results90[%d]);\n",results,idx,a);
            }else{
                int consumed=0;
                if(sscanf(s+end," and %63s%n",rhs91,&consumed)!=1||!consumed||s[end+consumed])goto done;
                int b=0;while(b<results&&strcmp(binary[b],rhs91))b++;
                if(b==results)goto done;
                fprintf(out,"results90[%d]=calc92_%d(results90[%d],results90[%d]);\n",results,idx,a,b);
            }
            strcpy(binary[results++],id);continue;
        }
        end=0;
        int form91=0;
        if(sscanf(s,"create %63s of type ByteBuffer set to slice of %63s from index %8[0-9] taking %8[0-9] bytes%n",id,handle,start91,width91,&end)==4&&end)form91=1;
        else if(sscanf(s,"create %63s of type ByteBuffer set to %63s joined with %63s%n",id,handle,rhs91,&end)==3&&end)form91=2;
        if(form91){
            if(s[end]||!identifier69(id)||!strcmp(id,"failure")||results>=32)goto done;
            for(int j=0;j<count;j++)if(!strcmp(id,names[j]))goto done;
            for(int j=0;j<addressesCount;j++)if(!strcmp(id,addresses82[j]))goto done;
            int a=0,b=0;
            while(a<results&&strcmp(binary[a],handle))a++;
            if(a==results)goto done;
            if(form91==2){
                while(b<results&&strcmp(binary[b],rhs91))b++;
                if(b==results)goto done;
                fprintf(out,"compose91(%d,%d,%d,0,0);\n",results,a,b);
            }else fprintf(out,"compose91(%d,%d,-1,%d,%d);\n",results,a,atoi(start91),atoi(width91));
            strcpy(binary[results++],id);continue;
        }
        end=0;
        char deadline98[9];
        if(sscanf(s,"create %63s of type ByteBuffer set to await first exchange within %8[0-9] milliseconds%n",id,deadline98,&end)==2&&end){
            if(s[end]||!atoi(deadline98)||results==32||!identifier69(id)||!strcmp(id,"failure"))goto done;
            for(int j=0;j<addressesCount;j++)if(!strcmp(id,addresses82[j]))goto done;
            unsigned int mask=0;
            for(int j=0;j<count;j++){
                if(!strcmp(id,names[j]))goto done;
                if(live85[j]!='X'||streamState[j]!=3)continue;
                if(len>126)goto done;
                mask|=1u<<j;
                events[len++]='x';events[len++]=(char)(65+j);
                live85[j]='-';streamState[j]=0;
            }
            if(!mask)goto done;
            strcpy(binary[results],id);
            fprintf(out,"first98(%uu,%d,%d);\n",mask,atoi(deadline98),results++);
            if(phase)phase=2;
            continue;
        }
        end=0;
        if(sscanf(s,"create %63s of type ByteBuffer set to await exchange on %63s%n",id,handle,&end)==2&&end){
            int k=0;while(k<count&&strcmp(names[k],handle))k++;
            if(s[end]||k==count||live85[k]!='X'||streamState[k]!=3||results==32||len>=128||
               !identifier69(id)||!strcmp(id,"failure"))goto done;
            for(int j=0;j<count;j++)if(!strcmp(id,names[j]))goto done;
            for(int j=0;j<addressesCount;j++)if(!strcmp(id,addresses82[j]))goto done;
            strcpy(binary[results],id);
            streamState[k]=0;events[len++]='=';events[len++]=(char)(65+k);
            fprintf(out,"take90(%d,%d);\n",k,results++);
            if(phase)phase=2;
            continue;
        }
        end=0;
        int mode90=0;
        if(sscanf(s,"show length of %63s%n",handle,&end)==1&&end)mode90=1;
        else if(sscanf(s,"show item at index %8[0-9] in %63s%n",index82,handle,&end)==2&&end)mode90=2;
        else if(sscanf(s,"show %63s%n",handle,&end)==1&&end&&!s[end])mode90=3;
        if(mode90){
            int k=0;while(k<results&&strcmp(binary[k],handle))k++;
            if(k<results){
                if(s[end])goto done;
                fprintf(out,"display90(%d,%d,%d);\n",k,mode90,mode90==2?atoi(index82):0);
                continue;
            }
            if(mode90!=3)goto done;
        }
        end=0;

        if(sscanf(s,"show %63s%n",handle,&end)==1&&end&&!s[end]){
            int j=0;while(j<addressesCount&&strcmp(handle,addresses82[j]))j++;
            if(j==addressesCount)goto done;
            fprintf(out,"puts(address%d);fflush(stdout);\n",j);
            continue;
        }
        end=0;
        int op=0;
        if(sscanf(s,"write argument at index %8[0-9] into process %63s%n",index82,handle,&end)==2&&end)op=1;
        else if(sscanf(s,"read from process %63s%n",handle,&end)==1&&end)op=2;
        else if(sscanf(s,"close input of process %63s%n",handle,&end)==1&&end)op=3;
        if(op){
            int slot=0;while(slot<count&&strcmp(names[slot],handle))slot++;
            int timeout=5000;
            if(op==2&&s[end]){
                char digits[9];int used=0;
                if(sscanf(s+end," within %8[0-9] milliseconds%n",digits,&used)!=1||!used||
                   (timeout=atoi(digits))<1)goto done;
                end+=used;
            }
            if(s[end]||slot==count||live85[slot]!='P'||!streamState[slot]||(op!=2&&streamState[slot]!=1))goto done;
            if(op==1)fprintf(out,"pump82(%d,argument80(%d),false,5000);\n",slot,atoi(index82));
            if(op==2)fprintf(out,"pump82(%d,NULL,true,%d);\n",slot,timeout);
            if(op==3){fprintf(out,"close_input82(%d);\n",slot);streamState[slot]=2;}
            continue;
        }
        end=0;
        if(len>=128)goto done;
        if(phase)phase=2;
        int slot=0;
        if(!strcmp(s,"cancel all requests")){
            int active=0;
            for(int k=0;k<count;k++)if(live85[k]!='-'){
                if(len>126)goto done;
                char kind=live85[k];active++;
                if(kind=='D')fprintf(out,"idiom_dns_cancel(&requests78[%d]);\n",k);
                else if(kind=='P')fprintf(out,"finish80(%d,true,0);\n",k);
                else fprintf(out,"end86(%d);\n",k);
                events[len++]=(char)(kind+32);events[len++]=(char)(65+k);
                live85[k]='-';streamState[k]=0;
            }
            if(!active)goto done;
            continue;
        }
        if(!strncmp(s,"show await first request ",25)){
            char digits[9],group[33]={0};int used=0,active=0;
            if(sscanf(s,"show await first request within %8[0-9] milliseconds%n",digits,&used)!=1||
               !used||s[used]||!atoi(digits))goto done;
            for(int k=0;k<count;k++){
                group[k]=live85[k]=='X'?(streamState[k]==3?'B':'-'):live85[k];
                if(group[k]!='-')active++;
            }
            if(!active&&!queues101)goto done;
            fprintf(out,"printf(\"%%d\\n\",ready100(\"%s\",%d));\n",group,atoi(digits));
            continue;
        }
        if(!strncmp(s,"await all requests ",19)){
            char digits[9];int used=0,active=0;
            if(sscanf(s,"await all requests within %8[0-9] milliseconds%n",digits,&used)!=1||
               !used||s[used]||!atoi(digits))goto done;
            char group94[33]={0};
            for(int k=0;k<count;k++){
                group94[k]=live85[k];
                if(live85[k]=='X'){
                    group94[k]=streamState[k]==3?'B':'-';
                    if(group94[k]=='B')active++;
                }
            }
            fprintf(out,"wait85(\"%s\",%d);\n",group94,atoi(digits));
            for(int k=0;k<count;k++)if(live85[k]!='-'&&live85[k]!='X'){
                if(len>126)goto done;
                events[len++]=(char)(live85[k]+32);events[len++]=(char)(65+k);
                streamState[k]=0;live85[k]='-';active++;
            }
            if(!active)goto done;
            continue;
        }
        char net86=0,offset86[9],timeout87[9];
        char size88[9];
        if(sscanf(s,"start exchange on %63s sending bytes from %63s receiving %8[0-9] bytes within %8[0-9] milliseconds%n",id,handle,size88,timeout87,&end)==4&&end){
            int a=0;while(a<results&&strcmp(binary[a],handle))a++;
            while(slot<count&&strcmp(names[slot],id))slot++;
            if(a==results||s[end]||!atoi(timeout87)||atoi(size88)>8388608||slot==count||live85[slot]!='X'||streamState[slot])goto done;
            streamState[slot]=3;events[len++]='=';events[len++]=(char)(65+slot);
            fprintf(out,"start91(%d,NULL,%d,%d,%d);\n",slot,atoi(size88),atoi(timeout87),a);
            continue;
        }
        end=0;
        if(sscanf(s,"start exchange on %63s sending hex argument at index %8[0-9] receiving %8[0-9] bytes within %8[0-9] milliseconds%n",id,offset86,size88,timeout87,&end)==4&&end){
            while(slot<count&&strcmp(names[slot],id))slot++;
            if(s[end]||!atoi(timeout87)||atoi(size88)>8388608||slot==count||live85[slot]!='X'||streamState[slot])goto done;
            streamState[slot]=3;events[len++]='=';events[len++]=(char)(65+slot);
            fprintf(out,"begin89(%d,argument80(%d),%d,%d);\n",slot,atoi(offset86),atoi(size88),atoi(timeout87));
            continue;
        }
        if(sscanf(s,"await exchange on %63s%n",id,&end)==1&&end&&!s[end]){
            while(slot<count&&strcmp(names[slot],id))slot++;
            if(slot==count||live85[slot]!='X'||streamState[slot]!=3)goto done;
            streamState[slot]=0;events[len++]='=';events[len++]=(char)(65+slot);
            fprintf(out,"collect89(%d,false);\n",slot);
            continue;
        }
        end=0;
        if(sscanf(s,"await exchange on %63s sending hex argument at index %8[0-9] receiving %8[0-9] bytes within %8[0-9] milliseconds%n",id,offset86,size88,timeout87,&end)==4&&end){
            while(slot<count&&strcmp(names[slot],id))slot++;
            if(s[end]||!atoi(timeout87)||slot==count||live85[slot]!='X'||streamState[slot])goto done;
            events[len++]='=';events[len++]=(char)(65+slot);
            fprintf(out,"duplex88(%d,argument80(%d),%d,%d);\n",slot,atoi(offset86),atoi(size88),atoi(timeout87));
            continue;
        }
        if(sscanf(s,"await exchange on %63s sending argument at index %8[0-9] within %8[0-9] milliseconds%n",id,offset86,timeout87,&end)==3&&end){
            while(slot<count&&strcmp(names[slot],id))slot++;
            if(s[end]||!atoi(timeout87)||slot==count||live85[slot]!='X'||streamState[slot])goto done;
            events[len++]='=';events[len++]=(char)(65+slot);
            fprintf(out,"exchange87(%d,argument80(%d),%d);\n",slot,atoi(offset86),atoi(timeout87));
            continue;
        }
        if(!strncmp(s,"close stream ",13)||!strncmp(s,"cancel stream ",14)){
            const char *name=s+(s[1]=='l'?13:14);
            while(slot<count&&strcmp(names[slot],name))slot++;
            if(slot==count||live85[slot]!='X'||(s[1]=='l'&&streamState[slot]))goto done;
            events[len++]='x';events[len++]=(char)(65+slot);live85[slot]='-';
            fprintf(out,"end86(%d);\n",slot);
            continue;
        }
        if(sscanf(s,"create %63s of type TcpStream set to start stream to \"%253[a-zA-Z0-9.:_-]\" at port %5[0-9]%n",id,arg,port,&end)==3&&end)net86='X';
        else
        if(sscanf(s,"create %63s of type TcpProbe set to start connection to \"%253[a-zA-Z0-9.:_-]\" at port %5[0-9]%n",id,arg,port,&end)==3&&end)net86='C';
        else if(sscanf(s,"create %63s of type TcpReadRequest set to start read from \"%253[a-zA-Z0-9.:_-]\" at port %5[0-9]%n",id,arg,port,&end)==3&&end)net86='R';
        else if(sscanf(s,"create %63s of type TcpWriteRequest set to start write of argument at index %8[0-9] to \"%253[a-zA-Z0-9.:_-]\" at port %5[0-9]%n",id,offset86,arg,port,&end)==4&&end)net86='W';
        else if(sscanf(s,"create %63s of type TcpAcceptRequest set to start accept at port %5[0-9]%n",id,port,&end)==2&&end)net86='A';
        if(net86){
            if(s[end]||!identifier69(id)||!strcmp(id,"failure")||count==32||atoi(port)<1||atoi(port)>65535)goto done;
            for(int j=0;j<addressesCount;j++)if(!strcmp(addresses82[j],id))goto done;
            for(int j=0;j<count;j++)if(!strcmp(names[j],id))goto done;
            slot=count++;strcpy(names[slot],id);live85[slot]=net86;
            events[len++]=net86;events[len++]=(char)(65+slot);
            if(net86=='A')fprintf(out,"start86(%d,NULL,\"%s\",NULL);\n",slot,port);
            else if(net86=='W')fprintf(out,"start86(%d,\"%s\",\"%s\",argument80(%d));\n",slot,arg,port,atoi(offset86));
            else fprintf(out,"start86(%d,\"%s\",\"%s\",NULL);\n",slot,arg,port);
            continue;
        }
        end=0;
        if(!strncmp(s,"create ",7)){
            if(sscanf(s,"create %63s of type string set to await resolution %63s%n",id,handle,&end)==2&&end){
                if(s[end]||addressesCount>=32||!identifier69(id)||!strcmp(id,"failure"))goto done;
                for(int j=0;j<addressesCount;j++)if(!strcmp(addresses82[j],id))goto done;
                for(int j=0;j<count;j++)if(!strcmp(names[j],id))goto done;
                while(slot<count&&strcmp(names[slot],handle))slot++;
                if(slot==count)goto done;
                strcpy(addresses82[addressesCount],id);
                live85[slot]='-';events[len++]='d';events[len++]=(char)(65+slot);
                fprintf(out,"char address%d[128];await81(%d,false,address%d,0);\n",addressesCount,slot,addressesCount);
                addressesCount++;continue;
            }
            end=0;
            bool dns=sscanf(s,"create %63s of type DnsRequest set to start resolution of \"%253[a-zA-Z0-9.:_-]\" at port %5[0-9]%n",id,arg,port,&end)==3;
            char index[9];
            bool dynamic=false;
            if(!dns){
                end=0;
                dynamic=sscanf(s,"create %63s of type DnsRequest set to start resolution of argument at index %8[0-9] at port %5[0-9]%n",id,index,port,&end)==3;
                dns=dynamic;
            }
            if(dns){
                if(!end||s[end]||atoi(port)<1||atoi(port)>65535)goto done;
            }else{
                end=0;
                if(sscanf(s,"create %63s of type ProcessHandle set to start process at \"%255[a-zA-Z0-9/._-]\"%n",id,arg,&end)!=2||!end||arg[0]!='/')goto done;
            }
            if(!identifier69(id)||!strcmp(id,"failure"))goto done;
            for(int j=0;j<addressesCount;j++)if(!strcmp(addresses82[j],id))goto done;
            while(slot<count&&strcmp(id,names[slot]))slot++;
            if(slot==count){
                if(count==32)goto done;
                strcpy(names[count++],id);
            }
            streamState[slot]=!dns&&!strncmp(s+end," capturing output with interactive input",40);
            live85[slot]=dns?'D':'P';events[len++]=live85[slot];
            if(dynamic)fprintf(out,"resolve78(%d,argument80(%d),\"%s\");\n",slot,atoi(index),port);
            else if(dns)fprintf(out,"resolve78(%d,\"%s\",\"%s\");\n",slot,arg,port);
            else if(!arguments79(out,slot,arg,s+end))goto done;
        }else{
            bool cancel=!strncmp(s,"cancel ",7);
            if(!cancel&&strncmp(s,"await ",6))goto done;
            s+=cancel?7:6;
            bool dns=!strncmp(s,"resolution ",11);
            char probe=!strncmp(s,"connection ",11)?'C':!strncmp(s,"read ",5)?'R':
                       !strncmp(s,"write ",6)?'W':!strncmp(s,"accept ",7)?'A':0;
            if(!probe&&!dns&&strncmp(s,"process ",8))goto done;
            s=strchr(s,' ')+1;
            int timeout=0;
            char *limit=strstr(s," within ");
            if(limit){
                char digits[9];int used=0;
                if(cancel||sscanf(limit," within %8[0-9] milliseconds%n",digits,&used)!=1||!used||
                   limit[used]||(timeout=atoi(digits))<1)goto done;
                *limit=0;
            }
            char *suffix=strchr(s,' ');
            bool addresses=dns&&!cancel&&suffix&&!strcmp(suffix," showing addresses");
            if(addresses)*suffix=0;
            while(slot<count&&strcmp(s,names[slot]))slot++;
            if(slot==count)goto done;
            streamState[slot]=0;
            live85[slot]='-';events[len++]=probe?(char)(probe+32):dns?'d':'p';
            if(probe){
                if(cancel)fprintf(out,"end86(%d);\n",slot);
                else{
                    if(!timeout)goto done;
                    char only[33];memset(only,'-',slot);only[slot]=probe;only[slot+1]=0;
                    fprintf(out,"wait85(\"%s\",%d);\n",only,timeout);
                }
            }else
            if(dns&&cancel)fprintf(out,"idiom_dns_cancel(&requests78[%d]);\n",slot);
            else if(dns)fprintf(out,"await81(%d,%s,NULL,%d);\n",slot,addresses?"true":"false",timeout);
            else fprintf(out,"finish80(%d,%s,%d);\n",slot,cancel?"true":"false",timeout);
        }
        events[len++]=(char)(65+slot);
    }
    if(phase!=2)goto done;
    if(len){
        if(!trace80(events,len,traces[groups]))goto done;
        recovery[groups]=true;widths[groups++]=count;total+=count;
    }
    valid=true;
    fprintf(out,"clear90();idiom_issue_pop();\n}\nidiom_cleanup();return 0;\n}\n");
done:
    if(!valid&&line>0)snprintf(r76_diag,sizeof r76_diag,"IDIOM-S1|E5-ASYNC001|%d|%d",line,line<=3?1:13);
    free(buf);
    if(out&&fclose(out))valid=false;
    if(!valid||report){free(output);output=NULL;}
    if(valid&&report){
        FILE *proof=open_memstream(&output,&size);
        if(!proof)return NULL;
        if(groups==1)
            fprintf(proof,"{\"format\":\"IDIOM-REQUESTS-1\",\"executable_admission\":true,\"handles\":%d,\"transitions\":\"%s\"}\n",total,traces[0]);
        else{
            fprintf(proof,"{\"format\":\"IDIOM-REQUESTS-2\",\"executable_admission\":true,\"handles\":%d,\"scopes\":[",total);
            for(int i=0;i<groups;i++)
                fprintf(proof,"%s{\"handles\":%d,\"transitions\":\"%s\",\"branch\":\"%s\"}",i?",":"",widths[i],traces[i],recovery[i]?"recover":"attempt");
            fputs("]}\n",proof);
        }
        if(fclose(proof)){free(output);return NULL;}
    }
    return output;
}
