/* A replacement is an affine use in the child and a pending publication
 * into the parent. The planner checks the consuming site and loans. */
typedef struct {int row,decl[64],applied,count,lines[128],dest[128],sites[128],blocks[128],levels[64],armBody[33],ownerBody[64];
    char owner[64][64];} Promotion83;
static Promotion83 promotion83;
static int site84(int row){
    for(int i=0;i<promotion83.row;i++)if(promotion83.lines[i]==row)return i;
    return -1;
}
static char *prepare83(const char *source){
    char *copy=strdup(source),*text=copy,*raw=NULL;size_t size=0;
    FILE *f=open_memstream(&raw,&size);
    bool ok=false,mainSeen=false;int row=0;
    if(!copy||!f||strstr(source,"borrow ")||
       strstr(source,"TcpResource"))goto done;
    char *line;
    while((line=next81(&text))){
        row++;
        if(!strcmp(line,"    routine main of type action implements"))mainSeen=true;
        int indent=(int)strspn(line," ");
        char *word=line+indent;
        if(indent>=12&&!strncmp(word,"create mutable ",15)&&strstr(word," of type FileResource set to ")){
            int n=0,k=promotion83.count;
            if(!mainSeen||indent%4||k>=64||sscanf(word+15,"%63s of type FileResource set to %n",promotion83.owner[k],&n)!=1||
               !n||!identifier69(promotion83.owner[k]))goto done;
            for(int j=0;j<k;j++)if(!strcmp(promotion83.owner[j],promotion83.owner[k]))goto done;
            promotion83.levels[k]=indent;
            promotion83.decl[promotion83.count++]=row;
            fprintf(f,"%*screate %s\n",indent,"",word+15);
        }else if(indent>=16&&!strncmp(word,"set ",4)&&strstr(word," to move ")){
            int n=0;char dst[64],src[64];
            if(promotion83.row>=128||sscanf(word+4,"%63s to move %63s%n",dst,src,&n)!=2||
               !n||word[4+n]||!identifier69(src))goto done;
            int k=0;
            while(k<promotion83.count&&strcmp(dst,promotion83.owner[k]))k++;
            if(k==promotion83.count||promotion83.levels[k]+4!=indent)goto done;
            promotion83.dest[promotion83.row]=k;
            promotion83.lines[promotion83.row++]=row;
            fprintf(f,"%*sshow read resource close at %s\n",indent,"",src);
        }else if(*line||text)fprintf(f,"%s\n",line);
    }
    ok=promotion83.row>0;
done:
    if(f&&fclose(f))ok=false;
    free(copy);
    if(!ok||size>S1_SOURCE_MAX){free(raw);return NULL;}
    return raw;
}
