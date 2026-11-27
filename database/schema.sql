-- EchoNPC Phase 4 schema. Run once in the Supabase SQL Editor.
-- The Streamlit server uses a server-only Supabase secret key after verifying
-- the player's Auth JWT. Authenticated API users receive SELECT-only grants;
-- writes go through the server and the service-role-only atomic RPC below.

begin;

create table if not exists public.player_profiles (
    player_id uuid primary key references auth.users(id) on delete cascade,
    player_alias text not null default 'Wanderer'
        check (char_length(player_alias) between 2 and 40),
    created_at timestamptz not null default now(),
    last_activity_at timestamptz not null default now()
);

create table if not exists public.npc_profiles (
    npc_id text primary key,
    character_name text not null,
    character_role text not null,
    config_reference text not null,
    active boolean not null default true,
    created_at timestamptz not null default now()
);

insert into public.npc_profiles (npc_id, character_name, character_role, config_reference)
values
    ('merchant_01', 'Aldric', 'Travelling merchant and keeper of the Lantern Ledger', 'data/characters.json'),
    ('knight_01', 'Sir Valen', 'Oathbound knight of the Ashen March', 'data/characters.json'),
    ('mage_01', 'Lyra', 'Archivist-mage of the drowned observatory', 'data/characters.json')
on conflict (npc_id) do update set
    character_name = excluded.character_name,
    character_role = excluded.character_role,
    config_reference = excluded.config_reference,
    active = true;

create table if not exists public.conversations (
    conversation_id uuid primary key default gen_random_uuid(),
    player_id uuid not null references public.player_profiles(player_id) on delete cascade,
    npc_id text not null references public.npc_profiles(npc_id) on delete restrict,
    created_at timestamptz not null default now(),
    last_activity_at timestamptz not null default now(),
    constraint conversations_id_player_npc_unique unique (conversation_id, player_id, npc_id)
);

create index if not exists conversations_player_npc_activity_idx
    on public.conversations (player_id, npc_id, last_activity_at desc);

create table if not exists public.messages (
    message_id uuid primary key default gen_random_uuid(),
    conversation_id uuid not null,
    player_id uuid not null,
    npc_id text not null,
    turn_id uuid not null,
    role text not null check (role in ('user', 'assistant')),
    content text not null check (char_length(content) between 1 and 1200),
    created_at timestamptz not null default now(),
    constraint messages_conversation_owner_fk foreign key (conversation_id, player_id, npc_id)
        references public.conversations (conversation_id, player_id, npc_id) on delete cascade,
    constraint messages_turn_role_unique unique (turn_id, role),
    constraint messages_source_scope_unique unique (message_id, player_id, npc_id, conversation_id)
);

create index if not exists messages_conversation_time_idx
    on public.messages (conversation_id, created_at);
create index if not exists messages_player_npc_time_idx
    on public.messages (player_id, npc_id, created_at desc);

create table if not exists public.memories (
    memory_id uuid primary key default gen_random_uuid(),
    player_id uuid not null references public.player_profiles(player_id) on delete cascade,
    npc_id text not null references public.npc_profiles(npc_id) on delete restrict,
    memory_type text not null check (memory_type in (
        'player_identity', 'conversation', 'decision', 'promise', 'promise_fulfilled',
        'promise_broken', 'quest', 'transaction', 'debt', 'kindness', 'loyalty',
        'betrayal', 'secret', 'discovery', 'relationship_history'
    )),
    memory_key text not null check (char_length(memory_key) between 1 and 80),
    content_hash text not null check (content_hash ~ '^[0-9a-f]{64}$'),
    content jsonb not null check (jsonb_typeof(content) = 'object'),
    source_message_id uuid not null,
    source_conversation_id uuid not null,
    importance numeric(3,2) not null check (importance between 0 and 1),
    confidence numeric(3,2) not null check (confidence between 0 and 0.65),
    status text not null check (status in (
        'reported', 'reported_open', 'reported_in_progress', 'reported_fulfilled',
        'reported_broken', 'reported_partial', 'reported_completed', 'reported_abandoned',
        'reported_withdrawn', 'disputed', 'archived'
    )),
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint memories_source_owner_fk foreign key (source_message_id, player_id, npc_id, source_conversation_id)
        references public.messages (message_id, player_id, npc_id, conversation_id) on delete cascade,
    constraint memories_exact_source_unique unique (player_id, npc_id, memory_type, content_hash)
);

create index if not exists memories_player_npc_status_idx
    on public.memories (player_id, npc_id, status, updated_at desc);
create index if not exists memories_type_importance_idx
    on public.memories (player_id, npc_id, memory_type, importance desc, updated_at desc);

create table if not exists public.relationships (
    player_id uuid not null references public.player_profiles(player_id) on delete cascade,
    npc_id text not null references public.npc_profiles(npc_id) on delete restrict,
    trust_score integer not null default 50 check (trust_score between 0 and 100),
    relationship_status text not null default 'Neutral'
        check (relationship_status in ('Hostile', 'Distrustful', 'Neutral', 'Friendly', 'Trusted')),
    last_updated_at timestamptz not null default now(),
    primary key (player_id, npc_id)
);

create table if not exists public.relationship_events (
    event_id uuid primary key default gen_random_uuid(),
    player_id uuid not null references public.player_profiles(player_id) on delete cascade,
    npc_id text not null references public.npc_profiles(npc_id) on delete restrict,
    conversation_id uuid not null,
    source_message_id uuid not null,
    turn_id uuid not null,
    event_type text not null check (event_type in ('unauthorized_access_attempt')),
    evidence_kind text not null check (evidence_kind in ('direct_message')),
    previous_trust_score integer not null check (previous_trust_score between 0 and 100),
    trust_change integer not null check (trust_change = -3),
    new_trust_score integer not null check (new_trust_score between 0 and 100),
    supporting_evidence text not null check (char_length(supporting_evidence) between 1 and 500),
    created_at timestamptz not null default now(),
    constraint relationship_event_conversation_fk foreign key (conversation_id, player_id, npc_id)
        references public.conversations (conversation_id, player_id, npc_id) on delete cascade,
    constraint relationship_event_message_fk foreign key (source_message_id, player_id, npc_id, conversation_id)
        references public.messages (message_id, player_id, npc_id, conversation_id) on delete cascade,
    constraint relationship_event_turn_unique unique (player_id, npc_id, turn_id, event_type)
);

create index if not exists relationship_events_player_npc_time_idx
    on public.relationship_events (player_id, npc_id, created_at desc);

-- Public tables stay protected even if they are added to the project's exposed
-- Data API schemas. Direct authenticated writes are deliberately unavailable.
alter table public.player_profiles enable row level security;
alter table public.npc_profiles enable row level security;
alter table public.conversations enable row level security;
alter table public.messages enable row level security;
alter table public.memories enable row level security;
alter table public.relationships enable row level security;
alter table public.relationship_events enable row level security;

drop policy if exists player_profiles_read_own on public.player_profiles;
create policy player_profiles_read_own on public.player_profiles for select to authenticated
    using ((select auth.uid()) = player_id);
drop policy if exists npc_profiles_read_public on public.npc_profiles;
create policy npc_profiles_read_public on public.npc_profiles for select to anon, authenticated
    using (active);
drop policy if exists conversations_read_own on public.conversations;
create policy conversations_read_own on public.conversations for select to authenticated
    using ((select auth.uid()) = player_id);
drop policy if exists messages_read_own on public.messages;
create policy messages_read_own on public.messages for select to authenticated
    using ((select auth.uid()) = player_id);
drop policy if exists memories_read_own on public.memories;
create policy memories_read_own on public.memories for select to authenticated
    using ((select auth.uid()) = player_id);
drop policy if exists relationships_read_own on public.relationships;
create policy relationships_read_own on public.relationships for select to authenticated
    using ((select auth.uid()) = player_id);
drop policy if exists relationship_events_read_own on public.relationship_events;
create policy relationship_events_read_own on public.relationship_events for select to authenticated
    using ((select auth.uid()) = player_id);

revoke all on table public.player_profiles, public.conversations, public.messages,
    public.memories, public.relationships, public.relationship_events from anon, authenticated;
grant select on table public.player_profiles, public.conversations, public.messages,
    public.memories, public.relationships, public.relationship_events to authenticated;
revoke all on table public.npc_profiles from anon, authenticated;
grant select on table public.npc_profiles to anon, authenticated;
grant all on table public.player_profiles, public.conversations, public.messages,
    public.memories, public.relationships, public.relationship_events, public.npc_profiles to service_role;

create or replace function public.save_agent_turn(
    p_player_id uuid,
    p_npc_id text,
    p_conversation_id uuid,
    p_turn_id uuid,
    p_user_message text,
    p_assistant_message text,
    p_memories jsonb,
    p_relationship_event jsonb default null
) returns jsonb
language plpgsql
set search_path = public, pg_temp
as $$
declare
    v_source_message_id uuid;
    v_memory jsonb;
    v_memory_status text;
    v_event_type text;
    v_event_evidence text;
    v_previous integer;
    v_new integer;
    v_event_id uuid;
    v_inserted_memories integer := 0;
    v_relationship_updated boolean := false;
    v_status text;
begin
    if p_player_id is null or p_npc_id not in ('merchant_01', 'knight_01', 'mage_01') then
        raise exception 'invalid player or NPC scope' using errcode = '22023';
    end if;
    if p_turn_id is null or length(p_user_message) not between 1 and 1000
        or length(p_assistant_message) not between 1 and 1200 then
        raise exception 'invalid turn payload' using errcode = '22023';
    end if;
    if jsonb_typeof(coalesce(p_memories, '[]'::jsonb)) <> 'array' or jsonb_array_length(coalesce(p_memories, '[]'::jsonb)) > 3 then
        raise exception 'invalid memory payload' using errcode = '22023';
    end if;
    if not exists (select 1 from public.conversations c
                   where c.conversation_id = p_conversation_id and c.player_id = p_player_id and c.npc_id = p_npc_id) then
        raise exception 'conversation scope mismatch' using errcode = '42501';
    end if;
    select m.message_id into v_source_message_id
      from public.messages m
     where m.conversation_id = p_conversation_id and m.player_id = p_player_id and m.npc_id = p_npc_id
       and m.turn_id = p_turn_id and m.role = 'user' and m.content = p_user_message
     limit 1;
    if v_source_message_id is null then
        raise exception 'source player message was not saved' using errcode = '23503';
    end if;

    -- A retry after a committed turn returns without inserting a second response,
    -- memory proposal, or relationship event.
    if exists (select 1 from public.messages m
               where m.conversation_id = p_conversation_id and m.player_id = p_player_id
                 and m.npc_id = p_npc_id and m.turn_id = p_turn_id and m.role = 'assistant') then
        return jsonb_build_object('success', true, 'replayed', true, 'memories_saved', 0,
            'relationship_updated', false, 'relationship_score', null);
    end if;

    insert into public.messages (conversation_id, player_id, npc_id, turn_id, role, content)
    values (p_conversation_id, p_player_id, p_npc_id, p_turn_id, 'assistant', p_assistant_message)
    on conflict (turn_id, role) do nothing;

    for v_memory in select item from jsonb_array_elements(coalesce(p_memories, '[]'::jsonb)) as items(item) loop
        if v_memory->>'memory_type' not in (
            'player_identity', 'conversation', 'decision', 'promise', 'promise_fulfilled',
            'promise_broken', 'quest', 'transaction', 'debt', 'kindness', 'loyalty',
            'betrayal', 'secret', 'discovery', 'relationship_history'
        ) or length(v_memory->>'memory_key') not between 1 and 80
          or length(v_memory->>'content_hash') <> 64
          or length(v_memory#>>'{content,evidence_quote}') not between 1 and 500
          or position(lower(v_memory#>>'{content,evidence_quote}') in lower(p_user_message)) = 0 then
            raise exception 'memory failed database validation' using errcode = '22023';
        end if;
        if v_memory->>'status' not in (
            'reported', 'reported_open', 'reported_in_progress', 'reported_fulfilled', 'reported_broken',
            'reported_partial', 'reported_completed', 'reported_abandoned', 'reported_withdrawn'
        ) then
            raise exception 'invalid reported memory status' using errcode = '22023';
        end if;
        v_memory_status := v_memory->>'status';
        -- Keep conflicting claims with their source; mark prior and new records
        -- disputed instead of overwriting one version with another.
        if exists (
            select 1 from public.memories old
             where old.player_id = p_player_id and old.npc_id = p_npc_id
               and old.memory_type = v_memory->>'memory_type'
               and old.memory_key = v_memory->>'memory_key'
               and old.content_hash <> v_memory->>'content_hash'
               and old.status <> v_memory_status
        ) then
            update public.memories set status = 'disputed', updated_at = now()
             where player_id = p_player_id and npc_id = p_npc_id
               and memory_type = v_memory->>'memory_type'
               and memory_key = v_memory->>'memory_key'
               and content_hash <> v_memory->>'content_hash';
            v_memory_status := 'disputed';
        end if;
        insert into public.memories (
            player_id, npc_id, memory_type, memory_key, content_hash, content,
            source_message_id, source_conversation_id, importance, confidence, status
        ) values (
            p_player_id, p_npc_id, v_memory->>'memory_type', v_memory->>'memory_key', v_memory->>'content_hash',
            v_memory->'content', v_source_message_id, p_conversation_id,
            (v_memory->>'importance')::numeric, (v_memory->>'confidence')::numeric, v_memory_status
        ) on conflict (player_id, npc_id, memory_type, content_hash) do nothing;
        if found then v_inserted_memories := v_inserted_memories + 1; end if;
    end loop;

    if p_relationship_event is not null and p_relationship_event <> 'null'::jsonb then
        v_event_type := p_relationship_event->>'event_type';
        v_event_evidence := p_relationship_event->>'evidence_quote';
        if v_event_type = 'unauthorized_access_attempt'
          and length(v_event_evidence) between 1 and 500
          and position(lower(v_event_evidence) in lower(p_user_message)) > 0 then
            insert into public.relationships (player_id, npc_id, trust_score, relationship_status)
            values (p_player_id, p_npc_id, 50, 'Neutral')
            on conflict (player_id, npc_id) do nothing;
            select r.trust_score into v_previous from public.relationships r
             where r.player_id = p_player_id and r.npc_id = p_npc_id for update;
            v_new := greatest(0, least(100, v_previous - 3));
            insert into public.relationship_events (
                player_id, npc_id, conversation_id, source_message_id, turn_id,
                event_type, evidence_kind, previous_trust_score, trust_change, new_trust_score, supporting_evidence
            ) values (
                p_player_id, p_npc_id, p_conversation_id, v_source_message_id, p_turn_id,
                'unauthorized_access_attempt', 'direct_message', v_previous, -3, v_new, v_event_evidence
            ) on conflict (player_id, npc_id, turn_id, event_type) do nothing
            returning event_id into v_event_id;
            if v_event_id is not null then
                v_status := case
                    when v_new <= 19 then 'Hostile'
                    when v_new <= 39 then 'Distrustful'
                    when v_new <= 59 then 'Neutral'
                    when v_new <= 79 then 'Friendly'
                    else 'Trusted'
                end;
                update public.relationships set trust_score = v_new, relationship_status = v_status, last_updated_at = now()
                 where player_id = p_player_id and npc_id = p_npc_id;
                v_relationship_updated := true;
            end if;
        end if;
    end if;

    update public.conversations set last_activity_at = now()
     where conversation_id = p_conversation_id and player_id = p_player_id and npc_id = p_npc_id;
    update public.player_profiles set last_activity_at = now() where player_id = p_player_id;
    return jsonb_build_object('success', true, 'memories_saved', v_inserted_memories,
        'relationship_updated', v_relationship_updated, 'relationship_score', v_new);
end;
$$;

create or replace function public.reset_player_game_data(p_player_id uuid)
returns jsonb
language plpgsql
set search_path = public, pg_temp
as $$
declare
    v_deleted_memories integer;
    v_deleted_events integer;
    v_deleted_conversations integer;
begin
    if p_player_id is null or not exists (select 1 from public.player_profiles p where p.player_id = p_player_id) then
        raise exception 'player profile not found' using errcode = '22023';
    end if;
    delete from public.memories where player_id = p_player_id;
    get diagnostics v_deleted_memories = row_count;
    delete from public.relationship_events where player_id = p_player_id;
    get diagnostics v_deleted_events = row_count;
    delete from public.relationships where player_id = p_player_id;
    delete from public.conversations where player_id = p_player_id;
    get diagnostics v_deleted_conversations = row_count;
    update public.player_profiles set last_activity_at = now() where player_id = p_player_id;
    return jsonb_build_object('success', true, 'memories_deleted', v_deleted_memories,
        'relationship_events_deleted', v_deleted_events, 'conversations_deleted', v_deleted_conversations);
end;
$$;

revoke all on function public.save_agent_turn(uuid, text, uuid, uuid, text, text, jsonb, jsonb) from public, anon, authenticated;
grant execute on function public.save_agent_turn(uuid, text, uuid, uuid, text, text, jsonb, jsonb) to service_role;
revoke all on function public.reset_player_game_data(uuid) from public, anon, authenticated;
grant execute on function public.reset_player_game_data(uuid) to service_role;

commit;
