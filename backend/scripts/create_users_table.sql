-- Supabase PostgreSQL Schema for MoleculeIQ Users
-- Run this in your Supabase SQL Editor

CREATE TABLE IF NOT EXISTS public.users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    google_id TEXT UNIQUE,
    name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT,
    picture TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    last_login_at TIMESTAMPTZ DEFAULT NOW()
);

-- If migrating an existing table from Google OAuth to JWT email/password:
ALTER TABLE public.users ADD COLUMN IF NOT EXISTS password_hash TEXT;
ALTER TABLE public.users ALTER COLUMN google_id DROP NOT NULL;

-- Indexes for performance
CREATE INDEX IF NOT EXISTS idx_users_email ON public.users(email);

-- Enable RLS and add a permissive policy for public/anon access
ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Allow all operations for anon" ON public.users;

CREATE POLICY "Allow all operations for anon"
ON public.users
FOR ALL
TO public
USING (true)
WITH CHECK (true);
