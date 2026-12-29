/* Keep user issues distinct from runtime TaskFailure. One declared graph
 * issue with an immutable string message travels with the staging job. */
static char issue83[64];
typedef struct {
    int n,raises,shows,order[32];
    char names[8][64],types[8],*values[128][8];
} Issue84;
static Issue84 fields84;
static bool issueValues84(char *p){
    if(fields84.raises==128)return false;
    for(int i=0;i<fields84.n;i++){
        if(i){if(strncmp(p," and ",5))return false;p+=5;}
        char **v=&fields84.values[fields84.raises][i];
        if(fields84.types[i]=='s'){
            if(*p!='"')return false;
            *v=++p;p+=strcspn(p,"\"\\{}");
            if(*p!='"'||(!i&&p==*v))return false;
            *p++=0;
        }else{
            *v=p;
            char *end=strstr(p," and ");
            if(!end)end=p+strlen(p);
            if(fields84.types[i]=='b'){
                if(!((end-p==4&&!strncmp(p,"true",4))||(end-p==5&&!strncmp(p,"false",5))))return false;
            }else if(end-p!=19||strncmp(p,"number of arguments",19)){
                char *q=p+(*p=='-');
                if(q>=end||end-q>18||q+strspn(q,"0123456789")!=end)return false;
            }
            p=end;
        }
    }
    if(*p)return false;
    for(int i=1;i<fields84.n;i++)if(fields84.types[i]!='s'){
        char *end=strstr(fields84.values[fields84.raises][i]," and ");
        if(end)*end=0;
    }
    fields84.raises++;return true;
}
static bool issue83_lower(char *text,FILE *out){
    char *lines=text,*line=next81(&lines);
    if(!line||strncmp(line,"module ",7))return false;
    fprintf(out,"%s\n\n\n",line);
    line=next81(&lines);
    int end=0;
    if(!line||sscanf(line,"    issue %63s carries%n",issue83,&end)!=1||!end||line[end]||
       !identifier69(issue83)||!isupper((unsigned char)*issue83)||!strcmp(issue83,"TaskFailure")||
       !strcmp(issue83,"FileResourceFailure")||!strcmp(issue83,"AsyncFailure"))return false;
    line=next81(&lines);
    if(!line||strcmp(line,"        property message of type string"))return false;
    fields84=(Issue84){.n=1,.names={"message"},.types={'s'}};
    while(lines&&!strncmp(lines,"        property ",17)){
        char type[64],name[64];end=0;
        line=next81(&lines);
        if(fields84.n==8||sscanf(line,"        property %63s of type %63s%n",name,type,&end)!=2||
           !end||line[end]||!identifier69(name))return false;
        for(int j=0;j<fields84.n;j++)if(!strcmp(fields84.names[j],name))return false;
        if(strcmp(type,"string")&&strcmp(type,"integer")&&strcmp(type,"boolean"))return false;
        strcpy(fields84.names[fields84.n],name);fields84.types[fields84.n++]=*type;
        fputc('\n',out);
    }
    bool raised=false,caught=false,graph=false;
    while((line=next81(&lines))){
        if(!*line&&!lines)break;
        char *word=line+strspn(line," ");
        if(!strncmp(line,"        graph",13))graph=true;
        if(!strncmp(word,"raise ",6)){
            if(graph||strncmp(word+6,issue83,strlen(issue83)))return false;
            char *args=word+6+strlen(issue83);
            if(strncmp(args," taking \"",9))return false;
            if(!issueValues84(args+8))return false;
            fprintf(out,"%.*sraise TaskFailure taking \"Payload%d\"\n",(int)(word-line),line,fields84.raises-1);raised=true;
        }else if(!strncmp(line,"        recover taking ",23)){
            char name[64],type[64];end=0;
            if(!graph||caught||sscanf(line+23,"%63s of type %63s then%n",name,type,&end)!=2||
               !end||line[23+end]||strcmp(type,issue83)||!identifier69(name))return false;
            fprintf(out,"        recover taking %s of type TaskFailure then\n",name);caught=true;
            while((line=next81(&lines))){
                if(!*line&&!lines)break;
                if(strncmp(line,"            show ",17)||fields84.shows==32)return false;
                int index=0;
                if(strcmp(line+17,name)){
                    char field[64],obj[64];int used=0;
                    if(sscanf(line+17,"%63s from %63s%n",field,obj,&used)!=2||!used||line[17+used]||strcmp(obj,name))return false;
                    while(index<fields84.n&&strcmp(fields84.names[index],field))index++;
                    if(index==fields84.n)return false;
                }
                fields84.order[fields84.shows++]=index;
            }
            if(!fields84.shows)return false;
            fprintf(out,"            show %s\n",name);break;
        }else{
            if(strstr(line,"raise TaskFailure")||strstr(line,"    issue "))return false;
            fprintf(out,"%s\n",line);
        }
    }
    return raised&&caught&&!ferror(out);
}
