import { createClient } from '@supabase/supabase-js'

const SUPABASE_URL = 'https://mameoekicqcubqkindov.supabase.co'
const SUPABASE_ANON_KEY = 'REDACTED_ANON_KEY' // redacted before first commit; moved to .env in fix #8

export const supabase = createClient(SUPABASE_URL, SUPABASE_ANON_KEY)