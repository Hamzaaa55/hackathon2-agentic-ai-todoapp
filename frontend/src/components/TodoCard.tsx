'use client';

import { motion } from 'framer-motion';
import { Todo } from '@/lib/api';
import { Check, Clock, Trash2, Calendar, Tag, Mic, Image, Type } from 'lucide-react';

interface TodoCardProps {
  todo: Todo;
  onToggle: (id: string) => void;
  onDelete: (id: string) => void;
}

const priorityColors = {
  high: 'from-red-500/20 to-red-500/5 border-red-500/30',
  medium: 'from-amber-500/20 to-amber-500/5 border-amber-500/30',
  low: 'from-green-500/20 to-green-500/5 border-green-500/30',
};

const sourceIcons = {
  text: Type,
  voice: Mic,
  image: Image,
};

export default function TodoCard({ todo, onToggle, onDelete }: TodoCardProps) {
  const SourceIcon = sourceIcons[todo.source_type] || Type;

  const formatDate = (dateStr: string | null) => {
    if (!dateStr) return null;
    const date = new Date(dateStr);
    return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
  };

  return (
    <motion.div
      layout
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, x: -100, scale: 0.9 }}
      whileHover={{ scale: 1.02 }}
      className={`glass-light p-4 border-l-4 card-hover ${
        todo.is_completed ? 'opacity-60' : ''
      } ${todo.priority === 'high' ? 'border-l-red-500' : todo.priority === 'medium' ? 'border-l-amber-500' : 'border-l-green-500'}`}
    >
      <div className="flex items-start gap-3">
        {/* Checkbox */}
        <motion.button
          whileTap={{ scale: 0.9 }}
          onClick={() => onToggle(todo.id)}
          className={`w-6 h-6 rounded-full border-2 flex items-center justify-center transition-all ${
            todo.is_completed
              ? 'bg-gradient-to-br from-primary-500 to-primary-600 border-transparent'
              : 'border-dark-500 hover:border-primary-500'
          }`}
        >
          {todo.is_completed && <Check className="w-4 h-4 text-white" />}
        </motion.button>

        {/* Content */}
        <div className="flex-1 min-w-0">
          <h3 className={`font-medium text-white ${todo.is_completed ? 'line-through text-dark-400' : ''}`}>
            {todo.title}
          </h3>
          
          {todo.description && (
            <p className="text-sm text-dark-400 mt-1 line-clamp-2">{todo.description}</p>
          )}

          {/* Meta */}
          <div className="flex items-center gap-3 mt-2 text-xs text-dark-500">
            {/* Due Date */}
            {todo.due_date && (
              <span className="flex items-center gap-1">
                <Calendar className="w-3 h-3" />
                {formatDate(todo.due_date)}
              </span>
            )}
            
            {/* Source */}
            <span className="flex items-center gap-1">
              <SourceIcon className="w-3 h-3" />
              {todo.source_type}
            </span>

            {/* Priority Badge */}
            <span className={`px-2 py-0.5 rounded-full text-[10px] uppercase font-medium ${
              todo.priority === 'high' ? 'bg-red-500/20 text-red-400' :
              todo.priority === 'medium' ? 'bg-amber-500/20 text-amber-400' :
              'bg-green-500/20 text-green-400'
            }`}>
              {todo.priority}
            </span>
          </div>
        </div>

        {/* Delete */}
        <motion.button
          whileHover={{ scale: 1.1 }}
          whileTap={{ scale: 0.9 }}
          onClick={() => onDelete(todo.id)}
          className="p-2 text-dark-500 hover:text-red-400 transition-colors"
        >
          <Trash2 className="w-4 h-4" />
        </motion.button>
      </div>
    </motion.div>
  );
}
