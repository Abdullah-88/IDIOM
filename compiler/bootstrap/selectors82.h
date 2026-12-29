/* Expand independent immutable selectors once per possible outcome vector.
 * All projections and all continuations are admitted by the typed core. */
typedef struct {char name[64],guard[128],alternate[64];int row,uses;} Selector82;
typedef struct {
    char **lines;
    int first,stop,count;
    Selector82 selectors[4];
    FILE *out;
} Split82;
static bool emit82(FILE *f,int row,int indent,const char *line){
    if(countRows82>=65535||ftell(f)>S1_SOURCE_MAX)return false;
    origin82[++countRows82]=row;
    return fprintf(f,"%*s%s\n",indent,"",line)>=0;
}
static bool branch82(Split82 *s,int depth,int choice){
    FILE *out=s->out;
    if(depth<s->count){
        Selector82 *sel=s->selectors+depth;
        return emit82(out,sel->row+1,12+depth*4,sel->guard)&&
               branch82(s,depth+1,choice)&&
               emit82(out,sel->row+3,12+depth*4,"otherwise")&&
               branch82(s,depth+1,choice|(1<<depth));
    }
    for(int i=s->first;i<s->stop;i++){
        const char *line=s->lines[i];
        if(strncmp(line,"            ",12))return false;
        char *changed=NULL;
        for(int k=0;k<s->count;k++){
            Selector82 *sel=s->selectors+k;
            char needle[180];
            snprintf(needle,sizeof needle," of type borrowed FileResource set to %s taking ",sel->name);
            const char *p=strstr(line,needle);
            if(!p||strncmp(line,"            create ",19))continue;
            if(choice&(1<<k)){
                size_t prefix=(size_t)(p-line)+strlen(needle)-8-strlen(sel->name);
                size_t size=strlen(line)+65;
                changed=malloc(size);if(!changed)return false;
                snprintf(changed,size,"%.*s%s%s",(int)prefix,line,sel->alternate,line+prefix+strlen(sel->name));
            }
            break;
        }
        bool ok=emit82(out,i,depth*4,changed?changed:line);
        free(changed);if(!ok)return false;
    }
    return true;
}
static bool split82(Split82 *s,char *copy){
    char *line;int n=0,mainrow=0;
    while((line=next81(&copy))){
        if(!copy&&!*line)break;
        if(++n>=65536)return false;
        s->lines[n]=line;
        if(!strcmp(line,"    routine main of type action implements"))mainrow=n;
    }
    if(!mainrow)return false;
    for(int i=1;i<mainrow;i++){
        char *start=s->lines[i];
        if(!strstr(start," giving back borrowed FileResource implements")||
           strncmp(s->lines[i+1],"        if number of arguments ",31))continue;
        if(i+5>mainrow||s->count==4||strncmp(start,"    routine ",12))return false;
        Selector82 *sel=s->selectors+s->count++;
        const char *end=strchr(start+12,' ');
        if(!end||end-start-12>63)return false;
        memcpy(sel->name,start+12,(size_t)(end-start-12));
        if(!identifier69(sel->name))return false;
        for(int j=0;j<s->count-1;j++)if(!strcmp(sel->name,s->selectors[j].name))return false;
        sel->row=i;snprintf(sel->alternate,64,"r82alternative%d",s->count);
        const char *guard=s->lines[i+1]+8,*test=guard+23;
        const char *ops[]={"is ","greater than ","less than ","at least ","at most "};
        bool valid=false;
        for(int j=0;j<5;j++){
            if(strncmp(test,ops[j],strlen(ops[j])))continue;
            const char *v=test+strlen(ops[j]);size_t digits=strspn(v,"0123456789");
            if(digits&&digits<=9&&!strcmp(v+digits," then"))valid=true;
        }
        if(!valid||strcmp(s->lines[i+3],"        otherwise"))return false;
        for(int j=2;j<=4;j+=2){
            char *arm=s->lines[i+j];
            if(strncmp(arm,"            give back ",22)||!identifier69(arm+22))return false;
        }
        strcpy(sel->guard,guard);i+=4;
    }
    if(s->count<2)return false;
    for(int i=1;i<=n;i++){
        char *row=s->lines[i];
        if(s->first&&!s->stop&&!strncmp(row,"        recover taking ",23))s->stop=i;
        for(int k=0;k<s->count;k++){
            Selector82 *sel=s->selectors+k;
            size_t length=strlen(sel->name);
            for(char *it=row;(it=strstr(it,sel->name));it+=length){
                if((it!=row&&(isalnum((unsigned char)it[-1])||it[-1]=='_'))||
                    isalnum((unsigned char)it[length])||it[length]=='_')continue;
                if(i==sel->row&&it==row+12)continue;
                const char *prefix=" of type borrowed FileResource set to ";
                if(i<=mainrow||s->stop||strncmp(row,"            create ",19)||
                   (size_t)(it-row)<strlen(prefix)||memcmp(it-strlen(prefix),prefix,strlen(prefix))||
                   strncmp(it+length," taking ",8)||strchr(row,'"'))return false;
                if(!s->first)s->first=i;
                sel->uses++;
            }
        }
    }
    if(!s->stop)return false;
    for(int k=0;k<s->count;k++)if(!s->selectors[k].uses)return false;
    int k=0;
    for(int i=1;i<=n;i++){
        if(i==s->first){
            if(!branch82(s,0,0))return false;
            i=s->stop-1;continue;
        }
        if(k<s->count&&i==s->selectors[k].row){
            Selector82 *sel=s->selectors+k++;
            char alternate[4096];
            if(snprintf(alternate,sizeof alternate,"    routine %s%s",sel->alternate,
                        s->lines[i]+12+strlen(sel->name))>=(int)sizeof alternate)return false;
            if(!emit82(s->out,i,0,s->lines[i])||!emit82(s->out,i+2,0,s->lines[i+2]+4)||
               !emit82(s->out,i,0,alternate)||!emit82(s->out,i+4,0,s->lines[i+4]+4))return false;
            i+=4;
        }else if(!emit82(s->out,i,0,s->lines[i]))return false;
    }
    return true;
}
static char *selectors82(const char *src){
    if(strstr(src,"r82alternative")||strchr(src,'\r'))return NULL;
    char *copy=strdup(src),*raw=NULL;size_t len=0;
    Split82 s={.lines=calloc(65536,sizeof(char *)),.out=open_memstream(&raw,&len)};
    bool ok=s.lines&&s.out&&copy&&split82(&s,copy);
    if(s.out&&fclose(s.out))ok=false;
    free(s.lines);free(copy);
    if(!ok||len>S1_SOURCE_MAX){free(raw);return NULL;}
    return raw;
}
