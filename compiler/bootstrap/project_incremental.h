/* Opt-in project lock and cache. Keep E3A no-overwrite build contract. */
static int e3b_lock_command(bool check,bool update){
    if(!e3_manifest())return cli_error("invalid or missing project manifest");
    E3Graph *first=calloc(1,sizeof *first);if(!first)return cli_error("out of memory");first->count=1;
    E3Graph *g=NULL;char *merged=NULL,*text=NULL;int rc=3;const char *source=e3b_entry;
    if(!e3_read(first,0,source)){rc=e3_diagnostic(first);goto done;}
    if(e3_has_import(first->m[0].raw)){
        g=e3_resolve(source,NULL,first->m[0].raw,first->bytes,&first->m[0].st,&merged);
        if(!g){rc=cli_error("out of memory");goto done;}if(g->err||!merged){rc=e3_diagnostic(g);goto done;}
    }
    text=e3b_lock_text(g,first->m[0].raw,first->bytes);if(!text){rc=cli_error("cannot fingerprint project");goto done;}
    if(check){rc=e3b_lock_matches(text)?0:platform_error(2,"E3B-LOCK002");if(!rc)puts("Lock matches project sources");goto done;}
    if(!update){if(!e3_create_file(E3B_LOCK,text)){rc=cli_error("lock exists or cannot create; use idiom lock --update");goto done;}}
    else {size_t n;char *old=e3b_read_file(E3B_LOCK,E3B_LOCK_MAX,&n,false,false);struct stat st;bool ok=old&&n>=strlen(E3B_LOCK_MAGIC)&&!memcmp(old,E3B_LOCK_MAGIC,strlen(E3B_LOCK_MAGIC))&&!lstat(E3B_LOCK,&st)&&st.st_nlink==1&&st.st_uid==geteuid();free(old);if(!ok){rc=cli_error("not a recognized local lock");goto done;}
        Target t=target_open(E3B_LOCK);rc=platform_atomic(&t,&first->m[0].st,text,strlen(text));if(t.fd>=0)close(t.fd);free(t.dir);if(rc)goto done;
    }
    puts("Wrote idiom.lock");rc=0;
done:free(text);free(merged);if(g)e3_free(g);e3_free(first);idiom_cleanup();return rc;
}
static int e3b_cache_clean(void){struct stat st;if(lstat(E3B_CACHE,&st))return errno==ENOENT?0:cli_error("cannot inspect cache");if(!e3b_cache_owned())return cli_error("not a recognized private cache");return unlink(E3B_CACHE)?cli_error("cannot remove cache"):0;}
static int e3b_project_flags(int argc,char **argv){int i=2;while(i<argc){if(!strcmp(argv[i],"--cached")&&!e3b_cached){e3b_cached=true;i++;}else if(!strcmp(argv[i],"--locked")&&!e3b_locked){e3b_locked=true;i++;}else break;}
    bool run=!strcmp(argv[1],"run");if(i<argc&&(!run||strcmp(argv[i],"--")))return platform_error(2,"S1-CLI001");
    if(e3b_cached&&!strcmp(argv[1],"check"))return platform_error(2,"S1-CLI001");
    int remaining=argc-i;char **a=calloc((size_t)remaining+3,sizeof *a);if(!a)return cli_error("out of memory");a[0]=argv[0];a[1]=argv[1];for(int j=0;j<remaining;j++)a[j+2]=argv[i+j];int rc=e3_project(argv[1],remaining+2,a);free(a);return rc;
}
