/* Canonical, flat connect task statements. Normalize into the existing
 * resource frontend and verify every operation against its AST line. */
typedef struct {
    char name[64],endpoint[264];
    int start,end,stream; char owner[64];const unsigned char *payload;size_t bytes;unsigned char value;
    bool cancel,opened,finished;
} Dial68;
typedef struct {int count;Dial68 items[32];} Dials68;
static bool dial68_name(const char *p,size_t len){
    return len&&len<64&&isalpha((unsigned char)*p)&&
        strspn(p,"abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_")==len;
}
static char *dial68_source(const char *src,Dials68 *plan){
    const char *start=" of type task handle set to start task connect at \"";
    const char *await=" of type TcpResource set to await task ";
    const char *cancel="            cancel task ";
    char *copy=strdup(src),*raw=NULL;
    size_t size=0;
    if(!copy)return NULL;
    FILE *f=open_memstream(&raw,&size);
    if(!f){free(copy);return NULL;}
    int line=0;
    bool valid=true;
    for(char *p=copy;*p;){
        char *next=strchr(p,'\n');
        if(next)*next++=0;else next=p+strlen(p);
        line++;
        const char *name=!strncmp(p,"            create ",19)?p+19:NULL;
        const char *space=name?strchr(name,' '):NULL;
        bool stop=!strncmp(p,cancel,strlen(cancel));
        if(space&&!strncmp(space,start,strlen(start))){
            if(plan->count>=32||!dial68_name(name,(size_t)(space-name))){valid=false;break;}
            const char *endpoint=space+strlen(start);
            size_t len=strlen(endpoint);
            if(len<2||len>264||endpoint[len-1]!='"'||strspn(endpoint,
               "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.:-[]_")!=len-1){valid=false;break;}
            Dial68 *entry=&plan->items[plan->count++];
            memcpy(entry->name,name,(size_t)(space-name));
            memcpy(entry->endpoint,endpoint,len-1);
            for(int k=0;k<plan->count-1;k++)if(!strcmp(plan->items[k].name,entry->name))valid=false;
            entry->start=line;
            fputs("            show 0\n",f);
        }else if(stop||(space&&!strncmp(space,await,strlen(await)))){
            const char *handle=stop?p+strlen(cancel):space+strlen(await);
            int k=0;
            while(k<plan->count&&strcmp(plan->items[k].name,handle))k++;
            if(k==plan->count||plan->items[k].end){valid=false;break;}
            Dial68 *entry=&plan->items[k];
            entry->end=line;entry->cancel=stop;
            if(stop)fputs("            show 0\n",f);
            else{
                if(!dial68_name(name,(size_t)(space-name))){valid=false;break;}
                fprintf(f,"            create %.*s of type TcpResource set to read resource connect at \"%s\"\n",
                        (int)(space-name),name,entry->endpoint);
            }
        }else fprintf(f,"%s\n",p);
        p=next;
    }
    free(copy);
    if(fclose(f)||!valid||!plan->count||size>S1_SOURCE_MAX){free(raw);return NULL;}
    return raw;
}
/* A pending request exclusively borrows a live owner. Normalize its start
   to a typed owner read for the IDIOM plan. Disjoint requests can overlap. A handle must be awaited or cancelled
   before other resource operations. Payloads reference the original rooted source. */
static char *stream75_source(const char *src,Dials68 *plan){
    const char *start=" of type task handle set to start task ";
    const char *accept=" of type TcpResource set to await task ";
    char *copy=strdup(src),*out=NULL;size_t bytes=0;
    if(!copy)return NULL;
    FILE *f=open_memstream(&out,&bytes);
    if(!f){free(copy);return NULL;}
    int active=0,line=0;bool valid=true;
    for(char *p=copy;*p&&valid;){
        char *next=strchr(p,'\n');if(next)*next++=0;else next=p+strlen(p);
        line++;
        char *s=!strncmp(p,"            ",12)?p+12:NULL;
        char *id=s&&!strncmp(s,"create ",7)?s+7:NULL;
        char *tail=id?strchr(id,' '):NULL;
        if(tail&&!strncmp(tail,start,strlen(start))){
            Dial68 *pending;
            if(plan->count>=32||!dial68_name(id,tail-id)){valid=false;break;}
            pending=&plan->items[plan->count++];
            memcpy(pending->name,id,tail-id);pending->start=line;
            for(int i=0;i<plan->count-1;i++)if(!strcmp(pending->name,plan->items[i].name))valid=false;
            const char *op=tail+strlen(start),*owner=NULL;
            if(!strncmp(op,"accept at ",10)){pending->stream=1;owner=op+10;}
            else if(!strncmp(op,"read byte at ",13)){pending->stream=2;owner=op+13;}
            else if(!strncmp(op,"send ",5)){
                pending->stream=3;const char *lit=op+5,*end=lit;
                if(*lit=='"'){
                    lit++;end=strchr(lit,'"');
                    if(!end||end==lit||end-lit>65536||strcspn(lit,"\\{}")<(size_t)(end-lit)){valid=false;break;}
                    pending->payload=(const unsigned char *)(src+(lit-copy));pending->bytes=end-lit;end++;
                }else{
                    size_t n=strspn(lit,"0123456789");
                    if(!n||n>3||atoi(lit)>255){valid=false;break;}
                    pending->value=(unsigned char)atoi(lit);end+=n;
                }
                if(strncmp(end," into ",6)){valid=false;break;}
                owner=end+6;
            }
            if(!owner||!dial68_name(owner,strlen(owner))){valid=false;break;}
            for(int k=0;k<plan->count-1;k++){
                Dial68 *other=&plan->items[k];
                if(!other->end&&!strcmp(other->owner,owner))valid=false;
            }
            active++;
            strcpy(pending->owner,owner);
            fprintf(f,"            show read resource %s at %s\n",pending->stream==1?"port":"byte",owner);
        }else if(active){
            if(!s){valid=false;break;}
            if(!strncmp(s,"show ",5)&&s[5]&&strspn(s+5,"0123456789")==strlen(s+5)){
                fprintf(f,"%s\n",p);p=next;continue;
            }
            const char *name=NULL;
            int expected=-1;
            if(!strncmp(s,"cancel task ",12)){name=s+12;expected=0;}
            else if(tail&&dial68_name(id,tail-id)&&!strncmp(tail,accept,strlen(accept))){
                name=tail+strlen(accept);expected=1;
            }else if(!strncmp(s,"show await task ",16)){name=s+16;expected=2;}
            else if(!strncmp(s,"await task ",11)){name=s+11;expected=3;}
            Dial68 *request=NULL;
            if(name)for(int k=0;k<plan->count;k++){
                Dial68 *other=&plan->items[k];
                if(!other->end&&!strcmp(name,other->name))request=other;
            }
            if(!request||(expected&&request->stream!=expected)){valid=false;break;}
            request->cancel=expected==0;
            request->end=line;
            active--;
            if(expected==1)
                fprintf(f,"            create %.*s of type TcpResource set to read resource accept at %s\n",(int)(tail-id),id,request->owner);
            else fputs("            show 0\n",f);
        }else fprintf(f,"%s\n",p);
        p=next;
    }
    free(copy);
    if(fclose(f)||!valid||active||!plan->count||bytes>S1_SOURCE_MAX){free(out);return NULL;}
    return out;
}
