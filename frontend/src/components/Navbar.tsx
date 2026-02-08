'use client';

import { useAuth } from '@/context/AuthContext';
import { motion } from 'framer-motion';
import { LogOut, Sparkles, User } from 'lucide-react';
import Link from 'next/link';

export default function Navbar() {
  const { user, signOut } = useAuth();

  return (
    <motion.nav
      initial={{ opacity: 0, y: -20 }}
      animate={{ opacity: 1, y: 0 }}
      className="glass border-b border-white/5 sticky top-0 z-50"
      style={{ borderRadius: 0 }}
    >
      <div className="max-w-5xl mx-auto px-6 py-4 flex items-center justify-between">
        {/* Logo */}
        <Link href="/dashboard" className="flex items-center gap-3">
          <motion.div
            whileHover={{ rotate: 180, scale: 1.1 }}
            transition={{ duration: 0.3 }}
            className="w-10 h-10 rounded-xl bg-gradient-to-br from-orange-500 to-rose-500 flex items-center justify-center shadow-glow"
          >
            <Sparkles className="w-5 h-5 text-white" />
          </motion.div>
          <span className="text-lg font-bold text-white">
            AI Todo
          </span>
        </Link>

        {/* User */}
        {user && (
          <div className="flex items-center gap-4">
            <div className="flex items-center gap-2 px-4 py-2 rounded-xl bg-white/5">
              <User className="w-4 h-4 text-orange-400" />
              <span className="text-sm text-slate-300">{user.email?.split('@')[0]}</span>
            </div>
            <motion.button
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
              onClick={signOut}
              className="p-2.5 rounded-xl bg-white/5 text-slate-400 hover:text-white hover:bg-red-500/20 transition-all"
            >
              <LogOut className="w-4 h-4" />
            </motion.button>
          </div>
        )}
      </div>
    </motion.nav>
  );
}
