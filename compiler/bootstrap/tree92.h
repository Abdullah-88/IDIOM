/* Closed file-tree grammar. Binding indices, never source names, enter C. */
typedef struct {char name[64];int kind;bool moved;} TreeVar92;
static int lookup92(TreeVar92 *vars,int count,const char *name,int kind){
    for(int i=0;i<count;i++)if(!strcmp(name,vars[i].name))
        return !kind||(!vars[i].moved&&kind==vars[i].kind)?i:-1;
    return -1;
}
static bool literal92(FILE *out,const char *s){
    size_t n=strlen(s);
    if(n<2||*s!='"'||s[n-1]!='"'||strcspn(s+1,"\"\\{}")!=n-2)return false;
    fputc('"',out);
    for(size_t i=1;i<n-1;i++)fprintf(out,"\\%03o",(unsigned char)s[i]);
    fputc('"',out);return true;
}
static char *tree92(const char *source){
    TreeVar92 vars[128]={0};
    char *copy=strdup(source),*cur=copy,*row,*result=NULL;
    size_t len=0;FILE *out=open_memstream(&result,&len);
    int count=0,line=0,mark=-1,readCount=0,end=0;
    char type[64],a[64],b[64],c[64],index[64],pattern[256];
    bool ok=false,body=false;
    if(!out||!copy)goto done;
#define NEXT92() (line++,row=next81(&cur))
#define EXACT92(value) do{if(!NEXT92()||strcmp(row,value))goto done;}while(0)
    if(!NEXT92()||sscanf(row,"module %63s contains%n",a,&end)!=1||!end||row[end]||!identifier69(a))goto done;
    end=0;
    if(!NEXT92()||sscanf(row,"    blueprint %63s defines%n",type,&end)!=1||!end||row[end]||
       strspn(row," ")!=4||!identifier69(type)||!isupper((unsigned char)*type)||!strcmp(type,"FileResource"))goto done;
    char owners[8][64]={0},links94[64]={0},field94[64],kind94[100];
    char labels[16][64];bool flags98[16]={0};int metadata=0,files=0;
    while(cur&&!strncmp(cur,"        property ",17)){
        end=0;
        if(!NEXT92()||strspn(row," ")!=8||sscanf(row," property %63s of type %99[^\n]%n",field94,kind94,&end)!=2||
           !end||row[end]||!identifier69(field94))goto done;
        snprintf(pattern,sizeof pattern,"list of %s",type);
        for(int k=0;k<files;k++)if(!strcmp(owners[k],field94))goto done;
        for(int k=0;k<metadata;k++)if(!strcmp(labels[k],field94))goto done;
        if(!strcmp(field94,links94))goto done;
        if(!strcmp(kind94,"FileResource")&&files<8)strcpy(owners[files++],field94);
        else if(!strcmp(kind94,"boolean")&&metadata<16){flags98[metadata]=true;strcpy(labels[metadata++],field94);}
        else if(!strcmp(kind94,"integer")&&metadata<16)strcpy(labels[metadata++],field94);
        else if(!strcmp(kind94,pattern)&&!*links94)strcpy(links94,field94);
        else goto done;
    }
    if(!files||!*links94)goto done;
    if(metadata)fprintf(out,"#define IDIOM_INTEGER_FIELDS %d\n",metadata);
    if(files>1)fprintf(out,"#define IDIOM_EXTRA_FILES %d\n",files-1);
    EXACT92("    routine main of type action implements");EXACT92("        attempt");
    fputs("#include \"idiom_tree92.h\"\nint main(int argc,char **argv){Frame92 f={0};(void)argc;(void)argv;\n",out);
    bool inner100=false,handled100=false;int guard101=0;
    while(NEXT92()){
        if(mark>=0&&!body&&!strcmp(row,"                attempt")){
            if(inner100||handled100)goto done;
            inner100=true;guard101++;
            fprintf(out,"Node92 *prior100=f.arena;size_t lengths100[128];for(int i=0;i<128;i++)lengths100[i]=f.lists[i].len;\n#define failed undo100_%d\n",guard101);
            continue;
        }
        if(inner100){
            if(!strcmp(row,"                recover taking failure of type FileResourceFailure then")){
                if(!body||!NEXT92()||strncmp(row,"                    show ",25))goto done;
                for(int k=mark;k<count;k++)if(!vars[k].moved)goto done;
                fprintf(out,"#undef failed\ncontinue;undo100_%d:while(f.arena!=prior100){Node92 *n=f.arena;f.arena=n->prior;fclose(n->payload);free(n->children.items);free(n);}for(int k=0;k<%d;k++)f.lists[k].len=lengths100[k];for(int k=%d;k<128;k++){free(f.lists[k].items);f.lists[k]=(Children92){0};f.nodes[k]=NULL;}puts(",guard101,mark,mark);
                if(!literal92(out,row+25))goto done;
                fputs(");\n",out);inner100=false;handled100=true;
                continue;
            }
            if(strspn(row," ")!=20||!strncmp(row+20,"show ",5))goto done;
            row+=4;
        }
        if(handled100&&mark>=0&&strspn(row," ")>12)goto done;
        int indent=strspn(row," ");
        if(mark>=0&&indent<=12){
            if(!body)goto done;
            for(int k=mark;k<count;k++)if(!vars[k].moved)goto done;
            count=mark;mark=-1;handled100=false;fputs("}\n",out);
        }
        if(!strcmp(row,"        recover taking failure of type FileResourceFailure then")){
            if(!readCount||!NEXT92()||strncmp(row,"            show ",17))goto done;
            fputs("finish92(&f);return 0;failed:finish92(&f);puts(",out);
            if(!literal92(out,row+17))goto done;
            fputs(");return 0;}\n",out);
            ok=!cur||!*cur;break;
        }
        if(indent!=(mark<0?12:16))goto done;
        char *s=row+indent;end=0;
        fprintf(out,"#line %d \"source.idiom\"\n",line);
        if(!strncmp(s,"for ",4)){
            if(handled100||mark>=0||sscanf(s,"for %63s of type integer from 0 to number of arguments minus 1 loop%n",index,&end)!=1||
               !end||s[end]||!identifier69(index)||lookup92(vars,count,index,0)>=0)goto done;
            mark=count;body=false;fputs("for(int ix=0;ix<argc-1;ix++){\n",out);continue;
        }
        body=true;
        if(!strncmp(s,"create ",7)){
            bool mut=!strncmp(s,"create mutable ",15);
            if(count==128||sscanf(s,mut?"create mutable %63s of type %n":"create %63s of type %n",a,&end)!=1||
               !end||!identifier69(a)||!strcmp(a,"failure")||(mark>=0&&!strcmp(a,index))||lookup92(vars,count,a,0)>=0)goto done;
            s+=end;
            TreeVar92 *v=vars+count;*v=(TreeVar92){0};strcpy(v->name,a);
            snprintf(pattern,sizeof pattern,"list of %s set to empty list of %s",type,type);
            if(mut){
                if(strcmp(s,pattern))goto done;
                v->kind=2;
            }else if(!strncmp(s,"FileResource set to read resource open at ",42)){
                v->kind=1;fprintf(out,"if(!open92(&f,%d,",count);
                snprintf(pattern,sizeof pattern,"argument at index %s",mark<0?"":index);
                if(mark>=0&&!strcmp(s+42,pattern))fputs("argv[ix+1]",out);
                else if(!literal92(out,s+42))goto done;
                fputs("))goto failed;\n",out);
            }else{
                snprintf(pattern,sizeof pattern,"%s set to build %s providing",type,type);
                if(strcmp(s,pattern))goto done;
                char values[16][32]={{0}};
                int slots[8],children=-1;
                for(int k=0;k<files;k++)slots[k]=-1;
                for(int f=0;f<=files+metadata;f++){
                    end=0;
                    if(!NEXT92()||strspn(row," ")!=indent+4+(inner100?4:0)||sscanf(row," %63s as %n",field94,&end)!=1||!end)goto done;
                    char *value=row+end;
                    int m=0;while(m<metadata&&strcmp(field94,labels[m]))m++;
                    if(m<metadata){
                        if(values[m][0])goto done;
                        if(flags98[m]){
                            if(!strcmp(value,"true"))strcpy(values[m],"1");
                            else if(!strcmp(value,"false"))strcpy(values[m],"0");
                            else goto done;
                        }
                        else if(mark>=0&&!strcmp(value,index))strcpy(values[m],"ix");
                        else if(!strcmp(value,"number of arguments"))strcpy(values[m],"(argc-1)");
                        else if(*value&&strlen(value)<=9&&strspn(value,"0123456789")==strlen(value))
                            snprintf(values[m],sizeof values[m],"%d",atoi(value));
                        else goto done;
                        continue;
                    }
                    end=0;
                    if(sscanf(value,"move %63s%n",kind94,&end)!=1||!end||value[end])goto done;
                    bool links=!strcmp(field94,links94);
                    int slot=lookup92(vars,count,kind94,links?2:1);
                    if(slot<0||slot<mark)goto done;
                    if(links){
                        if(children>=0)goto done;
                        children=slot;
                    }else{
                        int k=0;while(k<files&&strcmp(owners[k],field94))k++;
                        if(k==files||slots[k]>=0)goto done;
                        slots[k]=slot;
                    }
                    vars[slot].moved=true;
                }
                if(children<0||slots[0]<0)goto done;
                v->kind=3;
                fprintf(out,"build92(&f,%d,%d,%d);\n",count,slots[0],children);
                for(int k=0;k<metadata;k++)fprintf(out,"f.nodes[%d]->metadata[%d]=%s;\n",count,k,values[k]);
                for(int k=1;k<files;k++)
                    fprintf(out,"f.nodes[%d]->extra[%d]=f.nodes[%d];f.nodes[%d]=NULL;\n",count,k-1,slots[k],slots[k]);
            }
            count++;continue;
        }
        if(sscanf(s,"append all moving %63s into %63s%n",a,b,&end)==2&&end&&!s[end]){
            int from=lookup92(vars,count,a,2),to=lookup92(vars,count,b,2);
            if(from<0||to<0||from==to||from<mark)goto done;
            vars[from].moved=true;
            fprintf(out,"{Children92 *src=&f.lists[%d],*dst=&f.lists[%d];"
                        "if(src->len>SIZE_MAX/sizeof(Node92*)-dst->len)goto failed;"
                        "size_t total=src->len+dst->len;"
                        "if(total>dst->capacity){Node92 **items=realloc(dst->items,total*sizeof(Node92*));"
                        "if(!items)goto failed;dst->items=items;dst->capacity=total;}"
                        "for(size_t k=0;k<src->len;k++)dst->items[dst->len++]=src->items[k];"
                        "free(src->items);*src=(Children92){0};}\n",from,to);
            continue;
        }
        end=0;
        if(sscanf(s,"append move %63s into %63s%n",a,b,&end)==2&&end&&!s[end]){
            int node=lookup92(vars,count,a,3),list=lookup92(vars,count,b,2);
            if(node<0||list<0||node<mark)goto done;
            vars[node].moved=true;fprintf(out,"if(!push92(&f,%d,%d))goto failed;\n",list,node);continue;
        }
        int field=0;
        for(;field<files;field++){
            snprintf(pattern,sizeof pattern,"show read resource byte at %s from ",owners[field]);
            if(!strncmp(s,pattern,strlen(pattern)))break;
        }
        int m=0;
        if(field==files){
            for(;m<metadata;m++){
                snprintf(pattern,sizeof pattern,"show %s from ",labels[m]);
                if(!strncmp(s,pattern,strlen(pattern)))break;
            }
            if(m==metadata)goto done;
        }
        s+=strlen(pattern);int offsets[64],depth=0;
        while(!strncmp(s,"item at index ",14)){
            end=0;
            if(depth==64)goto done;
            if(sscanf(s,"item at index number of arguments minus 1 in %63s from %n",field94,&end)==1&&end){
                if(strcmp(field94,links94))goto done;
                offsets[depth++]=-1;
            }else{
                end=0;
                if(sscanf(s,"item at index %8[0-9] in %63s from %n",a,field94,&end)!=2||!end||strcmp(field94,links94))goto done;
                offsets[depth++]=atoi(a);
            }
            s+=end;
        }
        int node=lookup92(vars,count,s,3);
        if(node<0)goto done;
        fprintf(out,"{Node92 *node=f.nodes[%d];",node);
        while(depth){int at=offsets[--depth];
            if(at<0){fputs("if(argc<2||node->children.len<=(size_t)(argc-2))goto failed;node=node->children.items[argc-2];",out);continue;}
            fprintf(out,"if(node->children.len<=%d)goto failed;node=node->children.items[%d];",at,at);}
        if(field==files){
            if(flags98[m])fprintf(out,"puts(node->metadata[%d]?\"true\":\"false\");}\n",m);
            else fprintf(out,"printf(\"%%d\\n\",node->metadata[%d]);}\n",m);
            readCount++;continue;
        }
        if(field)fprintf(out,"node=node->extra[%d];",field-1);
        fputs("int value=fgetc(node->payload);if(ferror(node->payload))goto failed;printf(\"%d\\n\",value);}\n",out);
        readCount++;
    }
done:
    if(out&&fclose(out))ok=false;
    free(copy);
    if(!ok||len>S1_SOURCE_MAX){free(result);return NULL;}
    return result;
#undef NEXT92
#undef EXACT92
}
