static const char *const rel98[]={"greater than","less than","is","at least","at most"};
static bool valid_selector98(const Borrow94 *b){
    if(memcmp(b->magic,"BORROW2",8)||!id94(b->routine)||!strcmp(b->routine,"main")||
       b->origin[0]>1||b->origin[1]!=1-b->origin[0]||b->origin[2]>=5)return false;
    const char *digits=b->field[0];
    if(!memchr(digits,0,10)||!*digits||strspn(digits,"0123456789")!=strlen(digits)||
       (digits[0]=='0'&&digits[1]))return false;
    Borrow94 canonical={.magic="BORROW2",.arity=2,.width=1};
    strcpy(canonical.routine,b->routine);strcpy(canonical.field[0],digits);
    memcpy(canonical.origin,b->origin,3);
    return !memcmp(&canonical,b,sizeof canonical-sizeof canonical.digest);
}
#define SELECT98 "module %s contains\n    routine %s of type calculation taking %s of type borrowed FileResource and %s of type borrowed FileResource giving back borrowed FileResource implements\n        if number of arguments %s %s then\n            give back %s\n        otherwise\n            give back %s"
static bool selector98(char *src,Borrow94 *b){
    char module[64],first[64],second[64],yes[64],no[64],cmp[24],num[10];
    int end=0;
    if(sscanf(src,"module %63s contains\n    routine %63s of type calculation taking %63s of type borrowed FileResource and %63s of type borrowed FileResource giving back borrowed FileResource implements\n        if number of arguments %23[a-z ]%9[0-9] then\n            give back %63s\n        otherwise\n            give back %63s%n",module,b->routine,first,second,cmp,num,yes,no,&end)!=8||
        !end||(src[end]&&strcmp(src+end,"\n"))||!identifier69(module)||!identifier69(first)||
        !identifier69(second)||!strcmp(first,second))return false;
    if(!strcmp(yes,first)&&!strcmp(no,second))b->origin[1]=1;
    else if(!strcmp(yes,second)&&!strcmp(no,first))b->origin[0]=1;
    else return false;
    int op=0;char form[32];
    for(;op<5;op++){snprintf(form,sizeof form,"%s ",rel98[op]);if(!strcmp(cmp,form))break;}
    if(op==5)return false;
    char expected[1024];
    int n=snprintf(expected,sizeof expected,SELECT98,module,b->routine,first,second,rel98[op],num,yes,no);
    if(n!=end||strncmp(src,expected,end))return false;
    memcpy(b->magic,"BORROW2",8);b->arity=2;b->width=1;b->origin[2]=op;strcpy(b->field[0],num);
    return valid_selector98(b);
}
