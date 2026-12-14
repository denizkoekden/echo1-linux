/* SPDX-License-Identifier: GPL-2.0-only */
/*
 * drv_user.inc: Zeiger aus dem Nutzerraum in Kernelkopien umsetzen, bevor DRV_CallAPI sie anfasst.
 * Die alte Fassung griff direkt auf Nutzerspeicher zu; mit SW-PAN ist das ein Absturz.
 * Unbekannte Befehle werden abgelehnt. Keine globale Sperre: MSGQ_GET und LOCATE blockieren.
 */
#define U_NAME   256u
#define U_ARGC   64u
#define U_POOLS  64u
#define U_RWMAX  (16u << 20)

static DSP_STATUS u_str (const char * u, unsigned int max, char ** k)
{
    *k = NULL ;
    if (u == NULL) {
        return DSP_SOK ;
    }
    *k = strndup_user ((const char __user *) u, max) ;
    if (IS_ERR (*k)) {
        *k = NULL ;
        return DSP_EPOINTER ;
    }
    return DSP_SOK ;
}

static DSP_STATUS u_in (void * k, const void * u, size_t n)
{
    return copy_from_user (k, (const void __user *) u, n) ? DSP_EPOINTER : DSP_SOK ;
}

static DSP_STATUS u_out (void * u, const void * k, size_t n)
{
    return copy_to_user ((void __user *) u, k, n) ? DSP_EPOINTER : DSP_SOK ;
}

/* DSP-Programm laden: Pfad und Argumente */
static DSP_STATUS u_load (CMD_Args * k)
{
    DSP_STATUS  st ;
    char *      image = NULL ;
    char **     argv  = NULL ;
    char **     uargv = (char **) k->apiArgs.procLoadArgs.argv ;
    char *      uarg ;
    Uint32      argc  = k->apiArgs.procLoadArgs.argc ;
    Uint32      i ;

    if (argc > U_ARGC) {
        return DSP_EINVALIDARG ;
    }
    st = u_str (k->apiArgs.procLoadArgs.imagePath, PATH_MAX, &image) ;
    if (DSP_SUCCEEDED (st) && (argc != 0)) {
        argv = kcalloc (argc, sizeof (*argv), GFP_KERNEL) ;
        st = (argv != NULL) ? DSP_SOK : DSP_EMEMORY ;
        for (i = 0 ; (i < argc) && DSP_SUCCEEDED (st) ; i++) {
            st = u_in (&uarg, &uargv [i], sizeof (uarg)) ;
            if (DSP_SUCCEEDED (st)) {
                st = u_str (uarg, PAGE_SIZE, &argv [i]) ;
            }
        }
    }
    if (DSP_SUCCEEDED (st)) {
        if (trace) {
            pr_info ("dsplink: lade %s, %u Argumente\n", image ? image : "-", argc) ;
        }
        k->apiArgs.procLoadArgs.imagePath = image ;
        k->apiArgs.procLoadArgs.argv      = argv ;
        st = DRV_CallAPI (CMD_PROC_LOAD, k) ;
    }
    for (i = 0 ; (argv != NULL) && (i < argc) ; i++) {
        kfree (argv [i]) ;
    }
    kfree (argv) ;
    kfree (image) ;
    return st ;
}

/* Pool oeffnen: POOL_OpenParams -> SMAPOOL_Attrs -> zwei Tabellen */
static DSP_STATUS u_poolopen (CMD_Args * k)
{
    POOL_OpenParams * up = k->apiArgs.poolOpenArgs.params ;
    POOL_OpenParams   p ;
    SMAPOOL_Attrs     a ;
    void *            uattr ;
    Uint32            n = 0 ;
    Uint32 *          sizes = NULL ;
    Uint32 *          bufs  = NULL ;
    DSP_STATUS        st ;

    st = u_in (&p, up, sizeof (p)) ;
    if (DSP_FAILED (st)) {
        return st ;
    }
    uattr = p.params ;
    if (uattr != NULL) {
        st = u_in (&a, uattr, sizeof (a)) ;
        n  = a.numBufPools ;
        if (DSP_SUCCEEDED (st) && ((n == 0) || (n > U_POOLS))) {
            st = DSP_EINVALIDARG ;
        }
        if (DSP_FAILED (st)) {
            return st ;
        }
        sizes = memdup_user ((void __user *) a.bufSizes,   n * sizeof (Uint32)) ;
        bufs  = memdup_user ((void __user *) a.numBuffers, n * sizeof (Uint32)) ;
        if (IS_ERR (sizes) || IS_ERR (bufs)) {
            st = DSP_EPOINTER ;
            goto out ;
        }
        a.bufSizes   = sizes ;
        a.numBuffers = bufs ;
        p.params     = &a ;
    }
    k->apiArgs.poolOpenArgs.params = &p ;
    st = DRV_CallAPI (CMD_POOL_OPEN, k) ;
    if (DSP_SUCCEEDED (st) && DSP_SUCCEEDED (k->apiStatus)) {
        p.params = uattr ;
        st = u_out (up, &p, sizeof (p)) ;
    }
out:
    if (!IS_ERR (sizes)) {
        kfree (sizes) ;
    }
    if (!IS_ERR (bufs)) {
        kfree (bufs) ;
    }
    return st ;
}

/* DSP-Speicher lesen oder schreiben ueber einen Zwischenpuffer */
static DSP_STATUS u_rw (Uint32 cmd, CMD_Args * k)
{
    Bool       rd  = (cmd == CMD_PROC_READ) ;
    Uint32     n   = rd ? k->apiArgs.procReadArgs.numBytes : k->apiArgs.procWriteArgs.numBytes ;
    void *     ub  = rd ? k->apiArgs.procReadArgs.buffer   : k->apiArgs.procWriteArgs.buffer ;
    void *     kb ;
    DSP_STATUS st = DSP_SOK ;

    if ((n == 0) || (n > U_RWMAX)) {
        return DSP_EINVALIDARG ;
    }
    kb = kvzalloc (n, GFP_KERNEL) ;
    if (kb == NULL) {
        return DSP_EMEMORY ;
    }
    if (rd) {
        k->apiArgs.procReadArgs.buffer = kb ;
    }
    else {
        k->apiArgs.procWriteArgs.buffer = kb ;
        st = u_in (kb, ub, n) ;
    }
    if (DSP_SUCCEEDED (st)) {
        st = DRV_CallAPI (cmd, k) ;
    }
    if (rd && DSP_SUCCEEDED (st) && DSP_SUCCEEDED (k->apiStatus)) {
        st = u_out (ub, kb, n) ;
    }
    kvfree (kb) ;
    return st ;
}

/* Befehle, deren Argumente nur Werte sind oder die selbst kopieren */
static Bool u_plain (Uint32 cmd)
{
    switch (cmd) {
    case CMD_PROC_SETUP:            /* ldrv_os.c kopiert selbst */
    case CMD_PROC_DESTROY:
    case CMD_PROC_START:
    case CMD_PROC_STOP:
    case CMD_PROC_DETACH:
    case CMD_PROC_ISLASTDESTROY:
    case CMD_PROC_ISLASTDETACH:
    case CMD_PROC_CLEANUP:
#if defined (CHNL_COMPONENT)
    case CMD_DRV_GETCHNLMAPTABLE_ADDRESS:
#endif
#if defined (MSGQ_COMPONENT)
    case CMD_MSGQ_TRANSPORTCLOSE:
    case CMD_MSGQ_CLOSE:
    case CMD_MSGQ_RELEASE:
    case CMD_MSGQ_ALLOC:
    case CMD_MSGQ_FREE:
    case CMD_MSGQ_PUT:
    case CMD_MSGQ_GET:
    case CMD_MSGQ_SETERRORHANDLER:
#endif
#if defined (POOL_COMPONENT)
    case CMD_POOL_CLOSE:
    case CMD_POOL_FREE:
    case CMD_POOL_WRITEBACK:
    case CMD_POOL_INVALIDATE:
#endif
#if defined (MPCS_COMPONENT)
    case CMD_MPCS_MAPREGION:
#endif
#if defined (RINGIO_COMPONENT)
    case CMD_RINGIO_MAPREGION:
#endif
#if defined (MPLIST_COMPONENT)
    case CMD_MPLIST_MAPREGION:
#endif
#if defined (NOTIFY_COMPONENT)
    case CMD_NOTIFY_INITIALIZE:
    case CMD_NOTIFY_FINALIZE:
    case CMD_NOTIFY_REGISTER:
    case CMD_NOTIFY_UNREGISTER:
    case CMD_NOTIFY_NOTIFY:
#endif
    case CMD_IDM_INIT:
    case CMD_IDM_EXIT:
    case CMD_IDM_DELETE:
    case CMD_IDM_RELEASEID:
        return TRUE ;
    default:
        return FALSE ;
    }
}

static DSP_STATUS u_call (Uint32 cmd, CMD_Args * u)
{
    CMD_Args   k = *u ;             /* hier stehen Kernelzeiger, u geht zurueck an den Nutzer */
    DSP_STATUS st = DSP_SOK ;
    char *     name = NULL ;

    if (u_plain (cmd)) {
        return DRV_CallAPI (cmd, u) ;
    }

    switch (cmd) {
    case CMD_PROC_ATTACH: {
        PROC_Attrs a ;              /* dspCfgPtr bleibt ein Nutzerzeiger, ldrv_os.c kopiert */

        if (k.apiArgs.procAttachArgs.attr != NULL) {
            st = u_in (&a, k.apiArgs.procAttachArgs.attr, sizeof (a)) ;
            k.apiArgs.procAttachArgs.attr = &a ;
        }
        if (DSP_SUCCEEDED (st)) {
            st = DRV_CallAPI (cmd, &k) ;
        }
        break ;
    }
    case CMD_PROC_LOAD:
        st = u_load (&k) ;
        break ;
    case CMD_PROC_LOADSECTION:
        st = u_str (k.apiArgs.procLoadSectionArgs.imagePath, PATH_MAX, &name) ;
        k.apiArgs.procLoadSectionArgs.imagePath = name ;
        if (DSP_SUCCEEDED (st)) {
            st = DRV_CallAPI (cmd, &k) ;
        }
        break ;
    case CMD_PROC_READ:
    case CMD_PROC_WRITE:
        st = u_rw (cmd, &k) ;
        break ;
    case CMD_PROC_GETSTATE: {
        PROC_State v = 0 ;

        k.apiArgs.procGetStateArgs.procState = &v ;
        st = DRV_CallAPI (cmd, &k) ;
        if (DSP_SUCCEEDED (st)) {
            st = u_out (u->apiArgs.procGetStateArgs.procState, &v, sizeof (v)) ;
        }
        break ;
    }
    case CMD_PROC_GETSYMBOLADDRESS: {
        Uint32 v = 0 ;

        st = u_str (k.apiArgs.procGetSymbolAddressArgs.symbolName, U_NAME, &name) ;
        k.apiArgs.procGetSymbolAddressArgs.symbolName = name ;
        k.apiArgs.procGetSymbolAddressArgs.dspAddr    = &v ;
        if (DSP_SUCCEEDED (st)) {
            st = DRV_CallAPI (cmd, &k) ;
        }
        if (DSP_SUCCEEDED (st) && DSP_SUCCEEDED (k.apiStatus)) {
            st = u_out (u->apiArgs.procGetSymbolAddressArgs.dspAddr, &v, sizeof (v)) ;
        }
        break ;
    }
    case CMD_PROC_CONTROL: {
        ProcMemMapInfo m ;

        switch (k.apiArgs.procControlArgs.cmd) {
        case PROC_CTRL_CMD_MMU_ADD_ENTRY:
        case PROC_CTRL_CMD_MMU_DEL_ENTRY:
        case PROC_CTRL_CMD_MAP_DSPMEM:
        case PROC_CTRL_CMD_UNMAP_DSPMEM:
            break ;
        default:
            pr_warn ("dsplink: PROC_control %d abgelehnt\n", k.apiArgs.procControlArgs.cmd) ;
            return DSP_ENOTSUPPORTED ;
        }
        st = u_in (&m, k.apiArgs.procControlArgs.arg, sizeof (m)) ;
        k.apiArgs.procControlArgs.arg = &m ;
        if (DSP_SUCCEEDED (st)) {
            st = DRV_CallAPI (cmd, &k) ;
        }
        if (DSP_SUCCEEDED (st) && DSP_SUCCEEDED (k.apiStatus)) {
            st = u_out (u->apiArgs.procControlArgs.arg, &m, sizeof (m)) ;
        }
        break ;
    }
#if defined (MSGQ_COMPONENT)
    case CMD_MSGQ_TRANSPORTOPEN: {
        ZCPYMQT_Attrs a ;

        st = u_in (&a, k.apiArgs.msgqTransportOpenArgs.attrs, sizeof (a)) ;
        k.apiArgs.msgqTransportOpenArgs.attrs = &a ;
        if (DSP_SUCCEEDED (st)) {
            st = DRV_CallAPI (cmd, &k) ;
        }
        break ;
    }
    case CMD_MSGQ_OPEN: {
        MSGQ_Queue q = 0 ;

        st = u_str (k.apiArgs.msgqOpenArgs.queueName, U_NAME, &name) ;
        k.apiArgs.msgqOpenArgs.queueName = name ;
        k.apiArgs.msgqOpenArgs.msgqQueue = &q ;
        if (DSP_SUCCEEDED (st)) {
            st = DRV_CallAPI (cmd, &k) ;
        }
        if (DSP_SUCCEEDED (st) && DSP_SUCCEEDED (k.apiStatus)) {
            st = u_out (u->apiArgs.msgqOpenArgs.msgqQueue, &q, sizeof (q)) ;
        }
        break ;
    }
    case CMD_MSGQ_LOCATE: {
        MSGQ_Queue       q = 0 ;
        MSGQ_LocateAttrs a ;

        st = u_str (k.apiArgs.msgqLocateArgs.queueName, U_NAME, &name) ;
        if (DSP_SUCCEEDED (st) && (k.apiArgs.msgqLocateArgs.attrs != NULL)) {
            st = u_in (&a, k.apiArgs.msgqLocateArgs.attrs, sizeof (a)) ;
            k.apiArgs.msgqLocateArgs.attrs = &a ;
        }
        k.apiArgs.msgqLocateArgs.queueName = name ;
        k.apiArgs.msgqLocateArgs.msgqQueue = &q ;
        if (DSP_SUCCEEDED (st)) {
            st = DRV_CallAPI (cmd, &k) ;
        }
        if (DSP_SUCCEEDED (st) && DSP_SUCCEEDED (k.apiStatus)) {
            st = u_out (u->apiArgs.msgqLocateArgs.msgqQueue, &q, sizeof (q)) ;
        }
        break ;
    }
    case CMD_MSGQ_LOCATEASYNC: {
        MSGQ_LocateAsyncAttrs a ;

        st = u_str (k.apiArgs.msgqLocateAsyncArgs.queueName, U_NAME, &name) ;
        if (DSP_SUCCEEDED (st)) {
            st = u_in (&a, k.apiArgs.msgqLocateAsyncArgs.attrs, sizeof (a)) ;
        }
        k.apiArgs.msgqLocateAsyncArgs.queueName = name ;
        k.apiArgs.msgqLocateAsyncArgs.attrs     = &a ;
        if (DSP_SUCCEEDED (st)) {
            st = DRV_CallAPI (cmd, &k) ;
        }
        break ;
    }
    case CMD_MSGQ_COUNT: {
        Uint16 v = 0 ;

        k.apiArgs.msgqCountArgs.count = &v ;
        st = DRV_CallAPI (cmd, &k) ;
        if (DSP_SUCCEEDED (st) && DSP_SUCCEEDED (k.apiStatus)) {
            st = u_out (u->apiArgs.msgqCountArgs.count, &v, sizeof (v)) ;
        }
        break ;
    }
#endif
#if defined (POOL_COMPONENT)
    case CMD_POOL_OPEN:
        st = u_poolopen (&k) ;
        break ;
    case CMD_POOL_ALLOC: {
        Pvoid b = NULL ;

        k.apiArgs.poolAllocArgs.bufPtr = &b ;
        st = DRV_CallAPI (cmd, &k) ;
        if (DSP_SUCCEEDED (st)) {
            st = u_out (u->apiArgs.poolAllocArgs.bufPtr, &b, sizeof (b)) ;
        }
        break ;
    }
#endif
    case CMD_IDM_CREATE: {
        IDM_Attrs a ;

        st = u_in (&a, k.apiArgs.idmCreateArgs.attrs, sizeof (a)) ;
        if (DSP_SUCCEEDED (st) && (a.maxIds > 4096)) {
            st = DSP_EINVALIDARG ;
        }
        k.apiArgs.idmCreateArgs.attrs = &a ;
        if (DSP_SUCCEEDED (st)) {
            st = DRV_CallAPI (cmd, &k) ;
        }
        break ;
    }
    case CMD_IDM_ACQUIREID: {       /* idKey kopiert DRV_CallAPI selbst */
        Uint32 v = 0 ;

        k.apiArgs.idmAcquireIdArgs.id = &v ;
        st = DRV_CallAPI (cmd, &k) ;
        if (DSP_SUCCEEDED (st) && DSP_SUCCEEDED (k.apiStatus)) {
            st = u_out (u->apiArgs.idmAcquireIdArgs.id, &v, sizeof (v)) ;
        }
        break ;
    }
    default:
        pr_warn ("dsplink: Befehl 0x%x abgelehnt\n", cmd) ;
        return DSP_ENOTSUPPORTED ;
    }
    kfree (name) ;
    u->apiStatus = k.apiStatus ;
    return st ;
}

STATIC NORMAL_API DSP_STATUS DRV_CallUser (Uint32 cmd, CMD_Args * u)
{
    DSP_STATUS st ;

    if (trace) {
        pr_info ("dsplink: %s[%d] -> %u (%x %x %x %x %x)\n", current->comm, current->pid,
                 _IOC_NR (cmd), ((Uint32 *) u) [1], ((Uint32 *) u) [2], ((Uint32 *) u) [3],
                 ((Uint32 *) u) [4], ((Uint32 *) u) [5]) ;
    }
    st = u_call (cmd, u) ;
    if (trace || DSP_FAILED (st)) {
        pr_info ("dsplink: %s[%d] <- %u: %x, Ergebnis %x\n", current->comm, current->pid,
                 _IOC_NR (cmd), st, u->apiStatus) ;
    }
    return st ;
}
