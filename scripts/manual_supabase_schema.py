"""Catalog checks and scoped ACL handling for the manual Supabase installer."""

CONFIGURE_CATALOG = """SET LOCAL search_path = pg_catalog;
SET LOCAL quote_all_identifiers = off;
SET LOCAL standard_conforming_strings = on;
SET LOCAL datestyle = 'ISO, YMD';
SET LOCAL timezone = 'UTC';
"""

# These canonical PL/pgSQL bodies have no literals that span physical lines.
# The generator verifies that assumption before writing any SQL.
PORTABLE_FUNCTION_NAMES = ("guard_commitment", "immutable_record")
PORTABLE_FUNCTION = (
    "l.lanname='plpgsql' AND p.pronargs=0 AND p.proname IN ("
    + ", ".join(f"'{name}'" for name in PORTABLE_FUNCTION_NAMES) + ")"
)
FUNCTION_BODY = f"""CASE WHEN {PORTABLE_FUNCTION}
               THEN replace(p.prosrc,chr(13) || chr(10),chr(10)) ELSE p.prosrc END"""

CATALOG = f"""WITH rel AS (
    SELECT c.* FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
    WHERE n.nspname='piketopt' AND c.relkind IN ('r','p','S','v','m','f')
)
SELECT 'relation' AS kind, relname::text AS name,
       relkind::text || ':' || relrowsecurity || ':' || relforcerowsecurity
       || ':' || relpersistence::text || ':' || coalesce(am.amname,'') AS definition
FROM rel LEFT JOIN pg_am am ON am.oid=rel.relam
UNION ALL
SELECT 'column', r.relname || '.' || a.attname,
       jsonb_build_object('position',a.attnum,'type',format_type(a.atttypid,a.atttypmod),
          'not_null',a.attnotnull,'identity',a.attidentity,'generated',a.attgenerated,
          'default',pg_get_expr(d.adbin,d.adrelid),'type_default_collation',a.attcollation=t.typcollation,
          'collation',CASE WHEN a.attcollation<>t.typcollation THEN a.attcollation::regcollation::text END)::text
FROM rel r JOIN pg_attribute a ON a.attrelid=r.oid AND a.attnum>0 AND NOT a.attisdropped
JOIN pg_type t ON t.oid=a.atttypid
LEFT JOIN pg_attrdef d ON d.adrelid=r.oid AND d.adnum=a.attnum
UNION ALL
SELECT 'constraint', r.relname || '.' || c.conname,
       jsonb_build_object('type',c.contype,'columns',c.conkey,
          'foreign_table',CASE WHEN c.confrelid<>0 THEN c.confrelid::regclass::text END,
          'foreign_columns',c.confkey,'match',c.confmatchtype,'update',c.confupdtype,'delete',c.confdeltype,
          'delete_columns',c.confdelsetcols,'deferrable',c.condeferrable,'deferred',c.condeferred,
          'validated',c.convalidated,'no_inherit',c.connoinherit,'local',c.conislocal,
          'check',pg_get_expr(c.conbin,c.conrelid),
          'other',CASE WHEN c.contype NOT IN ('p','f','u','c') THEN pg_get_constraintdef(c.oid) END)::text
FROM rel r JOIN pg_constraint c ON c.conrelid=r.oid
UNION ALL
SELECT 'index', c.relname,
       jsonb_build_object('table',r.relname,'method',am.amname,'valid',i.indisvalid,'ready',i.indisready,
          'live',i.indislive,'primary',i.indisprimary,'unique',i.indisunique,
          'nulls_not_distinct',i.indnullsnotdistinct,'immediate',i.indimmediate,'exclusion',i.indisexclusion,
          'key_count',i.indnkeyatts,'column_count',i.indnatts,'columns',i.indkey::text,'options',i.indoption::text,
          'opclasses',ARRAY(SELECT format('%I.%I',ns.nspname,oc.opcname)
              FROM unnest(i.indclass) WITH ORDINALITY AS keys(oid,position)
              JOIN pg_opclass oc ON oc.oid=keys.oid JOIN pg_namespace ns ON ns.oid=oc.opcnamespace
              ORDER BY keys.position),
          'collations',ARRAY(SELECT CASE WHEN col.oid<>0 THEN col.oid::regcollation::text END
              FROM unnest(i.indcollation) WITH ORDINALITY AS col(oid,position) ORDER BY col.position),
          'expression',pg_get_expr(i.indexprs,i.indrelid),'predicate',pg_get_expr(i.indpred,i.indrelid))::text
FROM rel r JOIN pg_index i ON i.indrelid=r.oid JOIN pg_class c ON c.oid=i.indexrelid
JOIN pg_am am ON am.oid=c.relam
UNION ALL
SELECT 'trigger',r.relname || '.' || t.tgname,
       jsonb_build_object('type',t.tgtype,'enabled',t.tgenabled,'function',t.tgfoid::regprocedure::text,
          'constraint',con.conname,'constraint_table',
          CASE WHEN t.tgconstrrelid<>0 THEN t.tgconstrrelid::regclass::text END,
          'deferrable',t.tgdeferrable,'deferred',t.tginitdeferred,'columns',t.tgattr::text,
          'args',encode(t.tgargs,'hex'),'old_table',t.tgoldtable,'new_table',t.tgnewtable,
          'condition',CASE WHEN t.tgqual IS NOT NULL THEN pg_get_triggerdef(t.oid) END)::text
FROM rel r JOIN pg_trigger t ON t.tgrelid=r.oid AND NOT t.tgisinternal
LEFT JOIN pg_constraint con ON con.oid=t.tgconstraint
UNION ALL
SELECT 'function',p.oid::regprocedure::text,
       jsonb_build_object('return_type',p.prorettype::regtype::text,'set_return',p.proretset,
          'lang',l.lanname,'kind',p.prokind,'body',{FUNCTION_BODY},'config',p.proconfig,'volatility',p.provolatile,
          'security_definer',p.prosecdef,'strict',p.proisstrict,'leakproof',p.proleakproof,
          'parallel',p.proparallel,'arg_names',p.proargnames,'arg_modes',p.proargmodes,
          'args',pg_get_function_arguments(p.oid),'sql_body',CASE WHEN p.prosqlbody IS NOT NULL
               THEN pg_get_functiondef(p.oid) END)::text
FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace JOIN pg_language l ON l.oid=p.prolang
WHERE n.nspname='piketopt' AND p.prokind IN ('f','p')
UNION ALL
SELECT 'policy',r.relname || '.' || p.polname,'' FROM rel r JOIN pg_policy p ON p.polrelid=r.oid"""

# Only freshly created PiketOpt objects are ever passed to the remediation block.
PRIVATE_OBJECTS = """SELECT 'SCHEMA' AS kind, format('%I',n.nspname) AS name,
       n.nspowner AS owner, n.oid, 0::smallint AS column_number, NULL::name AS column_name,
       coalesce(n.nspacl,acldefault('n',n.nspowner)) AS acl
FROM pg_namespace n WHERE n.nspname IN ('piketopt','piketopt_meta')
UNION ALL
SELECT CASE WHEN c.relkind='S' THEN 'SEQUENCE' ELSE 'TABLE' END,
       format('%I.%I',n.nspname,c.relname),c.relowner,c.oid,0::smallint,NULL::name,
       coalesce(c.relacl,acldefault(CASE WHEN c.relkind='S' THEN 's'::"char" ELSE 'r'::"char" END,c.relowner))
FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
WHERE n.nspname IN ('piketopt','piketopt_meta') AND c.relkind IN ('r','p','S','v','m','f')
UNION ALL
SELECT 'COLUMN',format('%I.%I',n.nspname,c.relname),c.relowner,c.oid,a.attnum,a.attname,a.attacl
FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
JOIN pg_attribute a ON a.attrelid=c.oid AND a.attnum>0 AND NOT a.attisdropped AND a.attacl IS NOT NULL
WHERE n.nspname IN ('piketopt','piketopt_meta') AND c.relkind IN ('r','p','v','m','f')
UNION ALL
SELECT CASE WHEN p.prokind='p' THEN 'PROCEDURE' ELSE 'FUNCTION' END, p.oid::regprocedure::text,
       p.proowner,p.oid,0::smallint,NULL::name,coalesce(p.proacl,acldefault('f',p.proowner))
FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
WHERE n.nspname IN ('piketopt','piketopt_meta') AND p.prokind IN ('f','p')"""

NON_OWNER_ACL = """SELECT o.kind,o.name,o.column_name,a.grantee,a.privilege_type,a.is_grantable
FROM objects o CROSS JOIN LATERAL aclexplode(o.acl) a WHERE a.grantee<>o.owner"""

SCOPED_REVOKE = f"""DO $private_acl$
DECLARE
    entry record;
    grantee_sql text;
BEGIN
    FOR entry IN WITH objects AS ({PRIVATE_OBJECTS}),
        grants AS ({NON_OWNER_ACL})
        SELECT DISTINCT g.kind,g.name,g.column_name,g.grantee,r.rolname
        FROM grants g LEFT JOIN pg_roles r ON r.oid=g.grantee
    LOOP
        grantee_sql := CASE WHEN entry.grantee=0 THEN 'PUBLIC' ELSE format('%I',entry.rolname) END;
        IF entry.kind='COLUMN' THEN
            EXECUTE format('REVOKE ALL PRIVILEGES (%I) ON TABLE %s FROM %s CASCADE',
                entry.column_name,entry.name,grantee_sql);
        ELSE
            EXECUTE format('REVOKE ALL PRIVILEGES ON %s %s FROM %s CASCADE',
                entry.kind,entry.name,grantee_sql);
        END IF;
    END LOOP;
END $private_acl$;
"""

SECURITY_DETAILS = f"""WITH objects AS ({PRIVATE_OBJECTS}),
grants AS ({NON_OWNER_ACL}),
client_roles AS (
    SELECT oid,rolname FROM pg_roles WHERE rolname IN ('anon','authenticated','service_role')
),
client_principals AS (
    SELECT client.rolname AS client,principal.rolname AS principal,principal.oid
    FROM client_roles client JOIN pg_roles principal ON
        client.oid=principal.oid OR pg_has_role(client.oid,principal.oid,'SET')
), effective AS (
    SELECT o.kind,o.name,p.client,p.principal,priv.name AS privilege
    FROM objects o CROSS JOIN client_principals p
    CROSS JOIN LATERAL unnest(CASE o.kind
        WHEN 'SCHEMA' THEN ARRAY['USAGE','CREATE']
        WHEN 'TABLE' THEN ARRAY['SELECT','INSERT','UPDATE','DELETE','TRUNCATE','REFERENCES','TRIGGER',
            'COLUMN SELECT','COLUMN INSERT','COLUMN UPDATE','COLUMN REFERENCES'] ||
            CASE WHEN current_setting('server_version_num')::int>=170000 THEN ARRAY['MAINTAIN'] ELSE ARRAY[]::text[] END
        WHEN 'SEQUENCE' THEN ARRAY['USAGE','SELECT','UPDATE']
        WHEN 'FUNCTION' THEN ARRAY['EXECUTE']
        WHEN 'PROCEDURE' THEN ARRAY['EXECUTE']
        ELSE ARRAY[]::text[] END) priv(name)
    WHERE CASE
        WHEN o.kind='SCHEMA' THEN has_schema_privilege(p.oid,o.oid,priv.name)
        WHEN o.kind='TABLE' AND priv.name LIKE 'COLUMN %'
            THEN has_any_column_privilege(p.oid,o.oid,split_part(priv.name,' ',2))
        WHEN o.kind='TABLE' THEN has_table_privilege(p.oid,o.oid,priv.name)
        WHEN o.kind='SEQUENCE' THEN has_sequence_privilege(p.oid,o.oid,priv.name)
        ELSE has_function_privilege(p.oid,o.oid,priv.name)
    END
)
SELECT 'non_owner_acl' AS kind, concat_ws(' ',g.kind,g.name,g.column_name) AS name,
       'none' AS expected, format('%s %s%s',CASE WHEN g.grantee=0 THEN 'PUBLIC' ELSE r.rolname END,
           g.privilege_type,CASE WHEN g.is_grantable THEN ' WITH GRANT OPTION' ELSE '' END) AS actual
FROM grants g LEFT JOIN pg_roles r ON r.oid=g.grantee
UNION ALL
SELECT 'client_privilege',e.kind || ' ' || e.name,'none',
       format('%s %s via %s',e.client,e.privilege,e.principal) FROM effective e
UNION ALL
SELECT 'object_owner',o.kind || ' ' || o.name,pg_get_userbyid(app.nspowner)::text,pg_get_userbyid(o.owner)::text
FROM objects o JOIN pg_namespace app ON app.nspname='piketopt'
WHERE o.kind<>'COLUMN' AND o.owner<>app.nspowner
UNION ALL
SELECT 'client_owner_membership',o.kind || ' ' || o.name,'none',r.rolname::text
FROM objects o CROSS JOIN client_roles r
WHERE o.kind<>'COLUMN'
AND (pg_has_role(r.oid,o.owner,'USAGE') OR pg_has_role(r.oid,o.owner,'SET'))"""

DEFAULT_ACL_INFO = """SELECT 'default_acl' AS kind,
       format('%s / %s / %s',pg_get_userbyid(d.defaclrole),coalesce(n.nspname::text,'global'),
              d.defaclobjtype) AS name,
       'informational' AS expected,
       format('%s %s%s',CASE WHEN a.grantee=0 THEN 'PUBLIC' ELSE r.rolname END,
              a.privilege_type,CASE WHEN a.is_grantable THEN ' WITH GRANT OPTION' ELSE '' END) AS actual
FROM pg_default_acl d CROSS JOIN LATERAL aclexplode(d.defaclacl) a
LEFT JOIN pg_namespace n ON n.oid=d.defaclnamespace LEFT JOIN pg_roles r ON r.oid=a.grantee
WHERE a.grantee<>d.defaclrole
AND (d.defaclnamespace=0 OR n.nspname IN ('piketopt','piketopt_meta'))
AND d.defaclrole IN (SELECT oid FROM pg_roles WHERE rolname=current_user)
UNION ALL
SELECT 'client_role_membership',client.rolname::text,'informational',
       format('%s (inherits=%s, can_set=%s)',parent.rolname,pg_has_role(client.oid,parent.oid,'USAGE'),
              pg_has_role(client.oid,parent.oid,'SET'))
FROM pg_roles client JOIN pg_roles parent ON client.oid<>parent.oid AND pg_has_role(client.oid,parent.oid,'MEMBER')
WHERE client.rolname IN ('anon','authenticated','service_role')
UNION ALL
SELECT 'client_role_flags',rolname::text,'informational',
       format('superuser=%s, bypassrls=%s, inherit=%s',rolsuper,rolbypassrls,rolinherit)
FROM pg_roles WHERE rolname IN ('anon','authenticated','service_role')"""
