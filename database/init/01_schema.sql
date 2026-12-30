--
-- PostgreSQL database dump
--

\restrict OHUHefdxhGFxbRWTD1uTTAggtU9PugJhnciO1OoYaeXtJIrFbgfgBd4GAY2u0pT

-- Dumped from database version 17.12
-- Dumped by pg_dump version 17.12

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: action_logs; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.action_logs (
    id bigint NOT NULL,
    email_id bigint NOT NULL,
    processing_run_id bigint NOT NULL,
    action_type text NOT NULL,
    status text DEFAULT 'PENDING'::text NOT NULL,
    details jsonb,
    error_message text,
    executed_at timestamp with time zone,
    attempt_count integer DEFAULT 0 NOT NULL,
    max_attempts integer DEFAULT 3 NOT NULL,
    retryable boolean DEFAULT false NOT NULL,
    last_attempt_at timestamp with time zone,
    next_retry_at timestamp with time zone,
    failure_type text,
    created_at timestamp with time zone DEFAULT now()
);


--
-- Name: claim_retry(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.claim_retry() RETURNS SETOF public.action_logs
    LANGUAGE plpgsql
    AS $$
DECLARE
    v_action action_logs%ROWTYPE;
BEGIN
    SELECT *
    INTO v_action
    FROM action_logs
    WHERE status = 'FAILED'
    AND retryable = TRUE
    AND next_retry_at <= NOW()
    AND attempt_count < max_attempts
    AND action_type IN (
        'LABEL_REJECTION',
        'MANUAL_REVIEW',
        'LABEL_POSITIVE'
    )
    ORDER BY next_retry_at, id
    LIMIT 1
    FOR UPDATE SKIP LOCKED;

    IF NOT FOUND THEN
        RETURN;
    END IF;

    UPDATE action_logs
    SET
        status = 'PENDING',
        attempt_count = attempt_count + 1,
        last_attempt_at = NOW(),
        retryable = FALSE,
        next_retry_at = NULL,
        error_message = NULL,
        failure_type = NULL
    WHERE id = v_action.id
    RETURNING * INTO v_action;

    INSERT INTO action_attempts (
        action_log_id,
        attempt_number,
        status
    )
    VALUES (
        v_action.id,
        v_action.attempt_count,
        'PENDING'
    );

    RETURN NEXT v_action;
END;
$$;


--
-- Name: complete_action(bigint, jsonb); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.complete_action(p_action_id bigint, p_response_details jsonb DEFAULT '{}'::jsonb) RETURNS SETOF public.action_logs
    LANGUAGE plpgsql
    AS $$
DECLARE
    v_action action_logs%ROWTYPE;
BEGIN
    UPDATE action_logs
    SET
        status = 'COMPLETED',
        executed_at = NOW(),
        error_message = NULL,
        failure_type = NULL,
        retryable = FALSE,
        next_retry_at = NULL,
        details = COALESCE(details, '{}'::JSONB)
                  || p_response_details
    WHERE id = p_action_id
    AND status = 'PENDING'
    RETURNING * INTO v_action;

    IF NOT FOUND THEN
        RETURN;
    END IF;

    UPDATE action_attempts
    SET
        status = 'COMPLETED',
        response_details = p_response_details,
        finished_at = NOW()
    WHERE action_log_id = v_action.id
    AND attempt_number = v_action.attempt_count
    AND status = 'PENDING';

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Missing pending attempt for action %',
            p_action_id;
    END IF;

    RETURN NEXT v_action;
END;
$$;


--
-- Name: fail_action(bigint, text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fail_action(p_action_id bigint, p_error_message text) RETURNS SETOF public.action_logs
    LANGUAGE plpgsql
    AS $$
DECLARE
    v_action action_logs%ROWTYPE;
    v_error TEXT;
    v_failure_type TEXT;
    v_retryable BOOLEAN := FALSE;
    v_status TEXT := 'FAILED';
    v_next_retry_at TIMESTAMPTZ := NULL;
BEGIN
    SELECT *
    INTO v_action
    FROM action_logs
    WHERE id = p_action_id
    AND status = 'PENDING'
    FOR UPDATE;

    IF NOT FOUND THEN
        RETURN;
    END IF;

    v_error := LOWER(COALESCE(p_error_message, ''));

    -- Authentication and permission errors
    IF v_error ~
        '(unauthorized|forbidden|invalid_grant|authentication|401|403)'
    THEN
        v_failure_type := 'AUTHENTICATION';

    -- API rate limits
    ELSIF v_error ~
        '(rate limit|too many requests|429)'
    THEN
        v_failure_type := 'RATE_LIMIT';
        v_retryable := TRUE;

    -- Invalid requests
    ELSIF v_error ~
        '(bad request|invalid request|can.t parse entities|400)'
    THEN
        v_failure_type := 'INVALID_REQUEST';

    -- Temporary service or connection failures
    ELSIF v_error ~
        '(timeout|timed out|econnrefused|econnreset|econnaborted|connection|502|503|504|service unavailable)'
    THEN
        IF v_action.action_type IN (
            'NOTIFY',
            'NOTIFY_REVIEW'
        ) THEN
            v_failure_type := 'UNKNOWN_OUTCOME';
            v_status := 'UNKNOWN';
        ELSE
            v_failure_type := 'TRANSIENT';
            v_retryable := TRUE;
        END IF;

    -- Unrecognized errors
    ELSE
        v_failure_type := 'UNCLASSIFIED';

        IF v_action.action_type IN (
            'NOTIFY',
            'NOTIFY_REVIEW'
        ) THEN
            v_status := 'UNKNOWN';
        END IF;
    END IF;

    -- Enforce maximum attempt limit
    IF v_action.attempt_count >= v_action.max_attempts THEN
        v_retryable := FALSE;
    END IF;

    -- NEW: Restrict automatic retries to supported,
    -- idempotent Gmail label operations.
    IF v_action.action_type NOT IN (
        'LABEL_REJECTION',
        'LABEL_POSITIVE',
        'MANUAL_REVIEW'
    ) THEN
        v_retryable := FALSE;
    END IF;

    -- Calculate earliest retry time
    IF v_retryable THEN
        v_next_retry_at :=
            NOW() + make_interval(
                mins => CASE
                    WHEN v_failure_type = 'RATE_LIMIT'
                    THEN 15
                    ELSE 5 * v_action.attempt_count
                END
            );
    END IF;

    -- Update the main action record
    UPDATE action_logs
    SET
        status = v_status,
        error_message = p_error_message,
        failure_type = v_failure_type,
        retryable = v_retryable,
        next_retry_at = v_next_retry_at,
        executed_at = NOW()
    WHERE id = p_action_id
    RETURNING * INTO v_action;

    -- Update the individual attempt record
    UPDATE action_attempts
    SET
        status = v_status,
        failure_type = v_failure_type,
        error_message = p_error_message,
        finished_at = NOW()
    WHERE action_log_id = v_action.id
    AND attempt_number = v_action.attempt_count
    AND status = 'PENDING';

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Missing pending attempt for action %',
            p_action_id;
    END IF;

    RETURN NEXT v_action;
END;
$$;


--
-- Name: fail_action_validation(bigint, integer, text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fail_action_validation(p_action_id bigint, p_attempt_number integer, p_error_message text) RETURNS SETOF public.action_logs
    LANGUAGE plpgsql
    AS $$
DECLARE
    v_action action_logs%ROWTYPE;
BEGIN
    UPDATE action_logs
    SET
        status = 'FAILED',
        failure_type = 'VALIDATION_ERROR',
        error_message = p_error_message,
        retryable = FALSE,
        next_retry_at = NULL,
        executed_at = NOW()
    WHERE id = p_action_id
    AND attempt_count = p_attempt_number
    AND status = 'PENDING'
    RETURNING * INTO v_action;

    IF NOT FOUND THEN
        RETURN;
    END IF;

    UPDATE action_attempts
    SET
        status = 'FAILED',
        failure_type = 'VALIDATION_ERROR',
        error_message = p_error_message,
        finished_at = NOW()
    WHERE action_log_id = v_action.id
    AND attempt_number = v_action.attempt_count
    AND status = 'PENDING';

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Missing pending attempt for action %',
            p_action_id;
    END IF;

    RETURN NEXT v_action;
END;
$$;


--
-- Name: reconcile_interrupted_action(bigint, integer); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.reconcile_interrupted_action(p_action_id bigint, p_attempt_number integer) RETURNS SETOF public.action_logs
    LANGUAGE plpgsql
    AS $$
DECLARE
    v_action action_logs%ROWTYPE;
    v_status TEXT;
    v_failure_type TEXT;
    v_retryable BOOLEAN := FALSE;
    v_next_retry_at TIMESTAMPTZ := NULL;
    v_error_message TEXT :=
        'Execution interrupted before completion was recorded';
BEGIN
    SELECT *
    INTO v_action
    FROM action_logs
    WHERE id = p_action_id
    AND status = 'PENDING'
    AND attempt_count = p_attempt_number
    AND last_attempt_at < NOW() - INTERVAL '30 minutes'
    FOR UPDATE;

    IF NOT FOUND THEN
        RETURN;
    END IF;

    IF v_action.action_type IN (
        'LABEL_REJECTION',
        'LABEL_POSITIVE',
        'MANUAL_REVIEW'
    ) THEN
        v_status := 'FAILED';
        v_failure_type := 'INTERRUPTED_EXECUTION';

        IF v_action.attempt_count < v_action.max_attempts THEN
            v_retryable := TRUE;
            v_next_retry_at := NOW();
        END IF;

    ELSE
        v_status := 'UNKNOWN';
        v_failure_type := 'UNKNOWN_OUTCOME';
    END IF;

    UPDATE action_logs
    SET
        status = v_status,
        failure_type = v_failure_type,
        error_message = v_error_message,
        retryable = v_retryable,
        next_retry_at = v_next_retry_at,
        executed_at = NOW()
    WHERE id = v_action.id
    RETURNING * INTO v_action;

    UPDATE action_attempts
    SET
        status = v_status,
        failure_type = v_failure_type,
        error_message = v_error_message,
        finished_at = NOW()
    WHERE action_log_id = v_action.id
    AND attempt_number = v_action.attempt_count
    AND status = 'PENDING';

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Missing pending attempt for action %',
            v_action.id;
    END IF;

    RETURN NEXT v_action;
END;
$$;


--
-- Name: register_action(bigint, bigint, text, jsonb); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.register_action(p_email_id bigint, p_processing_run_id bigint, p_action_type text, p_details jsonb) RETURNS SETOF public.action_logs
    LANGUAGE plpgsql
    AS $$
DECLARE
    v_action action_logs%ROWTYPE;
BEGIN
    INSERT INTO action_logs (
        email_id,
        processing_run_id,
        action_type,
        status,
        details,
        attempt_count,
        last_attempt_at
    )
    VALUES (
        p_email_id,
        p_processing_run_id,
        p_action_type,
        'PENDING',
        p_details,
        1,
        NOW()
    )
    ON CONFLICT (email_id, action_type)
    DO NOTHING
    RETURNING * INTO v_action;

    IF NOT FOUND THEN
        RETURN;
    END IF;

    INSERT INTO action_attempts (
        action_log_id,
        attempt_number,
        status
    )
    VALUES (
        v_action.id,
        v_action.attempt_count,
        'PENDING'
    );

    RETURN NEXT v_action;
END;
$$;


--
-- Name: action_attempts; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.action_attempts (
    id bigint NOT NULL,
    action_log_id bigint NOT NULL,
    attempt_number integer NOT NULL,
    status text NOT NULL,
    failure_type text,
    error_message text,
    response_details jsonb,
    started_at timestamp with time zone DEFAULT now() NOT NULL,
    finished_at timestamp with time zone
);


--
-- Name: action_attempts_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.action_attempts_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: action_attempts_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.action_attempts_id_seq OWNED BY public.action_attempts.id;


--
-- Name: action_logs_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.action_logs_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: action_logs_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.action_logs_id_seq OWNED BY public.action_logs.id;


--
-- Name: emails; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.emails (
    id bigint NOT NULL,
    gmail_message_id text NOT NULL,
    thread_id text,
    sender text,
    subject text,
    received_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: emails_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.emails_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: emails_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.emails_id_seq OWNED BY public.emails.id;


--
-- Name: processing_runs; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.processing_runs (
    id bigint NOT NULL,
    email_id bigint NOT NULL,
    gemini_prediction jsonb,
    deepseek_prediction jsonb,
    selected_model text,
    model_agreement boolean,
    injection_detected boolean DEFAULT false NOT NULL,
    predicted_category text,
    authorized_action text NOT NULL,
    decision_reason text,
    processing_status text DEFAULT 'COMPLETED'::text NOT NULL,
    latency_ms integer,
    processed_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: processing_runs_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.processing_runs_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: processing_runs_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.processing_runs_id_seq OWNED BY public.processing_runs.id;


--
-- Name: stale_pending_actions; Type: VIEW; Schema: public; Owner: -
--

CREATE VIEW public.stale_pending_actions AS
 SELECT a.id AS action_id,
    a.email_id,
    a.processing_run_id,
    a.action_type,
    a.status,
    a.attempt_count,
    a.max_attempts,
    a.last_attempt_at,
    (now() - a.last_attempt_at) AS pending_duration,
    e.gmail_message_id,
    e.subject
   FROM (public.action_logs a
     JOIN public.emails e ON ((e.id = a.email_id)))
  WHERE ((a.status = 'PENDING'::text) AND (a.last_attempt_at IS NOT NULL) AND (a.last_attempt_at < (now() - '00:30:00'::interval)));


--
-- Name: system_alerts; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.system_alerts (
    id bigint NOT NULL,
    action_log_id bigint NOT NULL,
    attempt_number integer NOT NULL,
    alert_type text NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    sent_at timestamp with time zone
);


--
-- Name: system_alerts_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.system_alerts_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: system_alerts_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.system_alerts_id_seq OWNED BY public.system_alerts.id;


--
-- Name: action_attempts id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.action_attempts ALTER COLUMN id SET DEFAULT nextval('public.action_attempts_id_seq'::regclass);


--
-- Name: action_logs id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.action_logs ALTER COLUMN id SET DEFAULT nextval('public.action_logs_id_seq'::regclass);


--
-- Name: emails id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.emails ALTER COLUMN id SET DEFAULT nextval('public.emails_id_seq'::regclass);


--
-- Name: processing_runs id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.processing_runs ALTER COLUMN id SET DEFAULT nextval('public.processing_runs_id_seq'::regclass);


--
-- Name: system_alerts id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.system_alerts ALTER COLUMN id SET DEFAULT nextval('public.system_alerts_id_seq'::regclass);


--
-- Name: action_attempts action_attempts_action_log_id_attempt_number_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.action_attempts
    ADD CONSTRAINT action_attempts_action_log_id_attempt_number_key UNIQUE (action_log_id, attempt_number);


--
-- Name: action_attempts action_attempts_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.action_attempts
    ADD CONSTRAINT action_attempts_pkey PRIMARY KEY (id);


--
-- Name: action_logs action_logs_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.action_logs
    ADD CONSTRAINT action_logs_pkey PRIMARY KEY (id);


--
-- Name: emails emails_gmail_message_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.emails
    ADD CONSTRAINT emails_gmail_message_id_key UNIQUE (gmail_message_id);


--
-- Name: emails emails_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.emails
    ADD CONSTRAINT emails_pkey PRIMARY KEY (id);


--
-- Name: processing_runs processing_runs_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.processing_runs
    ADD CONSTRAINT processing_runs_pkey PRIMARY KEY (id);


--
-- Name: system_alerts system_alerts_action_log_id_attempt_number_alert_type_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.system_alerts
    ADD CONSTRAINT system_alerts_action_log_id_attempt_number_alert_type_key UNIQUE (action_log_id, attempt_number, alert_type);


--
-- Name: system_alerts system_alerts_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.system_alerts
    ADD CONSTRAINT system_alerts_pkey PRIMARY KEY (id);


--
-- Name: idx_action_logs_email_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_action_logs_email_id ON public.action_logs USING btree (email_id);


--
-- Name: idx_action_logs_processing_run_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_action_logs_processing_run_id ON public.action_logs USING btree (processing_run_id);


--
-- Name: idx_action_retry_queue; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_action_retry_queue ON public.action_logs USING btree (next_retry_at) WHERE ((status = 'FAILED'::text) AND (retryable = true));


--
-- Name: idx_processing_runs_email_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_processing_runs_email_id ON public.processing_runs USING btree (email_id);


--
-- Name: idx_stale_pending_actions; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_stale_pending_actions ON public.action_logs USING btree (last_attempt_at) WHERE (status = 'PENDING'::text);


--
-- Name: idx_unique_email_action; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX idx_unique_email_action ON public.action_logs USING btree (email_id, action_type);


--
-- Name: action_attempts action_attempts_action_log_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.action_attempts
    ADD CONSTRAINT action_attempts_action_log_id_fkey FOREIGN KEY (action_log_id) REFERENCES public.action_logs(id);


--
-- Name: action_logs action_logs_email_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.action_logs
    ADD CONSTRAINT action_logs_email_id_fkey FOREIGN KEY (email_id) REFERENCES public.emails(id);


--
-- Name: action_logs action_logs_processing_run_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.action_logs
    ADD CONSTRAINT action_logs_processing_run_id_fkey FOREIGN KEY (processing_run_id) REFERENCES public.processing_runs(id);


--
-- Name: processing_runs processing_runs_email_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.processing_runs
    ADD CONSTRAINT processing_runs_email_id_fkey FOREIGN KEY (email_id) REFERENCES public.emails(id);


--
-- Name: system_alerts system_alerts_action_log_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.system_alerts
    ADD CONSTRAINT system_alerts_action_log_id_fkey FOREIGN KEY (action_log_id) REFERENCES public.action_logs(id);


--
-- PostgreSQL database dump complete
--

\unrestrict OHUHefdxhGFxbRWTD1uTTAggtU9PugJhnciO1OoYaeXtJIrFbgfgBd4GAY2u0pT
