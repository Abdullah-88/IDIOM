/* Constant bounds in source-independent witness templates. Fold only pure
   arithmetic. All intermediates remain in 0..9999, including products. */
static bool bound94(const char **src,int min,int depth,int *value){
    if(depth>24)return false;
    int lhs=0;
    const char *p=*src;
    if(*p=='('){
        p++;
        if(!bound94(&p,0,depth+1,&lhs)||*p!=')')return false;
        p++;
    }else{
        size_t n=strspn(p,"0123456789");
        if(!n||n>4)return false;
        while(n--)lhs=lhs*10+(*p++-'0');
    }
    for(;;){
        char op=!strncmp(p," plus ",6)?'+':!strncmp(p," minus ",7)?'-':!strncmp(p," times ",7)?'*':0;
        int rank=op=='*'?2:1;
        if(!op||rank<min)break;
        p+=op=='+'?6:7;
        int rhs;
        if(!bound94(&p,rank+1,depth+1,&rhs))return false;
        lhs=op=='+'?lhs+rhs:op=='-'?lhs-rhs:lhs*rhs;
        if(lhs<0||lhs>9999)return false;
    }
    *value=lhs;*src=p;return true;
}
static int trips94(const char *src,char *var,int *width){
    int n=0,lo,hi,stride=1;
    if(sscanf(src,"for %63s of type integer from %n",var,&n)!=1||!n||!id82(var))return 0;
    const char *p=src+n;
    if(!bound94(&p,0,0,&lo))return 0;
    bool down=!strncmp(p," down to ",9);
    if(!down&&strncmp(p," to ",4))return 0;
    p+=down?9:4;
    if(!bound94(&p,0,0,&hi))return 0;
    if(!strncmp(p," stepping by ",13)){
        p+=13;
        if(!bound94(&p,0,0,&stride)||!stride)return 0;
    }
    int gap=down?lo-hi:hi-lo;
    if(gap<0||gap/stride>=32||strncmp(p," loop",5))return 0;
    *width=(int)(p-src)+5;
    return 1+gap/stride;
}
