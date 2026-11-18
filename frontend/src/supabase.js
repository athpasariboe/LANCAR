import { createClient } from '@supabase/supabase-js'
import { SUPABASE_URL, SUPABASE_ANON_KEY } from './config'

// Anon key memang boleh ada di browser; keamanan data dijaga oleh
// Row Level Security di Supabase dan pengecekan login di backend.
export const supabase = createClient(SUPABASE_URL, SUPABASE_ANON_KEY)
