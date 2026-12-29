static char *next81(char **lines){
    char *s=*lines;if(!s)return NULL;
    char *end=strchr(s,'\n');
    if(end)*end++=0;
    *lines=end;return s;
}
/* Retain actual access modes per lexical section. IDIOM validates
 * reuse and computes the union used for conservative graph scheduling. */
typedef struct {
    char name[64],formal[64][64];
    int count;
    bool shared[64];
} Critical81;
typedef struct {char worker[64];int row;uint64_t held,read;} Section82;
static Section82 sections82[1024];
static int sectionCount82,sectionError82;
static bool sectionPlan82(Critical81 *w,char *events,int len){
    events[len]=0;
    idiom_gc_root_node *mark=idiom_gc_root_mark();
    const char *input=platform_managed_source(events);
    idiom_gc_root(&input,idiom_gc_trace_string);
    idiom_list_int result=idiom_r_r82_sections(w->count,input);
    bool ok=result.len==(size_t)w->count;
    if(ok)for(int i=0;i<w->count;i++)w->shared[i]=result.data[i]==1;
    idiom_gc_root_restore(mark);
    return ok;
}
static int sectionAt82(const char *worker,int row){
    for(int i=sectionCount82-1;i>=0;i--)
        if(sections82[i].row<row&&!strcmp(sections82[i].worker,worker))return i;
    return -1;
}
static bool critical81_expand(char *text,FILE *out){
    Critical81 workers[64]={0},*active=NULL;
    int count=0,length=0;
    char events[16385];sectionError82=0;
    bool main_seen=false,body=false;
    char *lines=text,*s;
    while((s=next81(&lines))){
        sectionError82++;
        size_t width=strlen(s);
        while(width&&(s[width-1]==32||s[width-1]==9))s[--width]=0;
        if(!*s){if(lines)fputc('\n',out);continue;}
        if(ftell(out)>S1_SOURCE_MAX)return false;
        if(!strncmp(s,"    routine ",12)){
            if(active&&(!body||!sectionPlan82(active,events,length)))return false;
            active=NULL;
            if(!strcmp(s,"    routine main of type action implements"))main_seen=true;
            char *params=strstr(s," and ");
            if(params&&strstr(params," of type borrowed mutex")){
                char sink[64],payload[64];int n=0;
                if(main_seen||count>=64)return false;
                active=&workers[count++];
                if(sscanf(s,"    routine %63s of type action taking %63s of type channel of %63s%n",
                          active->name,sink,payload,&n)!=3||s+n!=params)return false;
                fprintf(out,"%.*s implements\n",n,s);
                char *p=params;
                while(strncmp(p," implements",11)){
                    int i=active->count;
                    if(i>=64||strncmp(p," and ",5))return false;
                    n=0;
                    if(sscanf(p," and %63s of type borrowed mutex%n",active->formal[i],&n)!=1||
                       !n||!identifier69(active->formal[i])||!strcmp(sink,active->formal[i]))return false;
                    for(int j=0;j<i;j++)if(!strcmp(active->formal[j],active->formal[i]))return false;
                    active->count++;p+=n;
                }
                if(strcmp(p," implements")||!lines)return false;
                length=0;body=false;continue;
            }
        }
        if(active){
            if(!strncmp(s,"        under ",14)){
                if((length&&!body)||sectionCount82>=1024||length>=16384)return false;
                Section82 *section=&sections82[sectionCount82++];
                *section=(Section82){.row=sectionError82};
                strcpy(section->worker,active->name);
                events[length++]=';';
                char *p=s+8;
                while(*p){
                    bool shared=!strncmp(p,"under shared lock ",18);
                    if(!shared&&strncmp(p,"under lock ",11))return false;
                    p+=shared?18:11;
                    size_t len=strcspn(p," ");
                    int i=0;
                    while(i<active->count&&(strlen(active->formal[i])!=len||memcmp(p,active->formal[i],len)))i++;
                    if(i==active->count||length>16382)return false;
                    events[length++]=shared?'R':'W';events[length++]=(char)(33+i);
                    section->held|=UINT64_C(1)<<i;
                    if(shared)section->read|=UINT64_C(1)<<i;
                    p+=len;
                    if(*p){p++;if(!*p)return false;}
                }
                fputc('\n',out);body=false;continue;
            }
            if(!length||strncmp(s,"            ",12))return false;
            for(int i=0;i<active->count;i++){
                const char *p=s;size_t len=strlen(active->formal[i]);
                while((p=strstr(p,active->formal[i]))){
                    if(!isalnum((unsigned char)p[-1])&&p[-1]!='_'&&
                       !isalnum((unsigned char)p[len])&&p[len]!='_')return false;
                    p+=len;
                }
            }
            s+=4;body=true;
        }else if(main_seen&&!strncmp(s,"            start ",18)){
            char worker[64],label[64];int n=0;
            if(sscanf(s+18,"%63s as %63s%n",worker,label,&n)!=2||!n)return false;
            Critical81 *w=NULL;
            for(int j=0;j<count;j++)if(!strcmp(worker,workers[j].name))w=&workers[j];
            if(w){
                char *p=s+18+n;
                fprintf(out,"%.*s",18+n,s);
                for(int j=0;j<w->count;j++){
                    char arg[64];const char *sep=j?" and ":" taking ";
                    if(strncmp(p,sep,strlen(sep)))return false;
                    p+=strlen(sep);
                    if(sscanf(p,"%63s%n",arg,&n)!=1||!identifier69(arg))return false;
                    fprintf(out," under %slock %s",w->shared[j]?"shared ":"",arg);
                    p+=n;
                }
                if(*p&&strncmp(p," after ",7)&&strncmp(p," when ",6))return false;
                s=p;
            }
        }
        fprintf(out,"%s\n",s);
    }
    return !active&&count&&main_seen&&!ferror(out);
}
static char *critical81(const char *src){
    if(!strstr(src,"\n            create ")||(!strstr(src," of type mutex set to new mutex\n")&&!strstr(src,"append new mutex into ")&&!strstr(src,"new list of mutex of size number of arguments")&&!strstr(src,"new list of mutex of size integer from argument at index "))||strchr(src,'\r'))return NULL;
    char *copy=strdup(src),*out=NULL;size_t size=0;
    FILE *f=open_memstream(&out,&size);
    bool ok=f&&copy&&critical81_expand(copy,f);
    if(f&&fclose(f))ok=false;
    free(copy);
    if(!ok||size>S1_SOURCE_MAX){free(out);return NULL;}
    return out;
}
