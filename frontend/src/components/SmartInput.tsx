'use client';

import { useState, useRef } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { api } from '@/lib/api';
import { Sparkles, Mic, Camera, Send, X, Loader2 } from 'lucide-react';

interface SmartInputProps {
  onTodoCreated: () => void;
}

export default function SmartInput({ onTodoCreated }: SmartInputProps) {
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [mode, setMode] = useState<'text' | 'voice' | 'image'>('text');
  const [message, setMessage] = useState('');
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [isRecording, setIsRecording] = useState(false);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);

  const handleTextSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim()) return;

    setLoading(true);
    try {
      const result = await api.smartCreate(input);
      setMessage(result.message);
      setInput('');
      onTodoCreated();
      setTimeout(() => setMessage(''), 3000);
    } catch (error) {
      setMessage('❌ Failed to create todo');
    } finally {
      setLoading(false);
    }
  };

  const handleVoiceStart = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mediaRecorder = new MediaRecorder(stream);
      mediaRecorderRef.current = mediaRecorder;
      audioChunksRef.current = [];

      mediaRecorder.ondataavailable = (e) => {
        audioChunksRef.current.push(e.data);
      };

      mediaRecorder.onstop = async () => {
        const blob = new Blob(audioChunksRef.current, { type: 'audio/webm' });
        const file = new File([blob], 'recording.webm', { type: 'audio/webm' });
        
        setLoading(true);
        try {
          const result = await api.voiceToTodo(file);
          setMessage(`✅ Created from voice: "${result.transcription}"`);
          onTodoCreated();
          setTimeout(() => setMessage(''), 3000);
        } catch (error) {
          setMessage('❌ Voice processing failed');
        } finally {
          setLoading(false);
        }

        stream.getTracks().forEach(track => track.stop());
      };

      mediaRecorder.start();
      setIsRecording(true);
    } catch (error) {
      setMessage('❌ Microphone access denied');
    }
  };

  const handleVoiceStop = () => {
    mediaRecorderRef.current?.stop();
    setIsRecording(false);
  };

  const handleImageUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setLoading(true);
    try {
      const result = await api.imageToTodos(file);
      setMessage(`✅ Created ${result.todos.length} todos from image!`);
      onTodoCreated();
      setTimeout(() => setMessage(''), 3000);
    } catch (error) {
      setMessage('❌ Image processing failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="glass p-6">
      {/* Mode Tabs */}
      <div className="flex gap-2 mb-4">
        {[
          { id: 'text', icon: Sparkles, label: 'Smart Text' },
          { id: 'voice', icon: Mic, label: 'Voice' },
          { id: 'image', icon: Camera, label: 'Image' },
        ].map((item) => (
          <motion.button
            key={item.id}
            whileHover={{ scale: 1.05 }}
            whileTap={{ scale: 0.95 }}
            onClick={() => setMode(item.id as 'text' | 'voice' | 'image')}
            className={`flex items-center gap-2 px-4 py-2 rounded-xl transition-all ${
              mode === item.id
                ? 'bg-gradient-to-r from-primary-600 to-primary-700 text-white shadow-glow'
                : 'bg-white/5 text-dark-400 hover:text-white'
            }`}
          >
            <item.icon className="w-4 h-4" />
            <span className="text-sm font-medium">{item.label}</span>
          </motion.button>
        ))}
      </div>

      {/* Text Input */}
      <AnimatePresence mode="wait">
        {mode === 'text' && (
          <motion.form
            key="text"
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
            onSubmit={handleTextSubmit}
            className="flex gap-3"
          >
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Try: 'Kal gym jana hai 5 bajey' or 'Call mom tomorrow urgent'"
              className="input-glass flex-1 px-4 py-3"
              disabled={loading}
            />
            <motion.button
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
              type="submit"
              disabled={loading || !input.trim()}
              className="btn-glow px-6 py-3 rounded-xl disabled:opacity-50"
            >
              {loading ? <Loader2 className="w-5 h-5 animate-spin" /> : <Send className="w-5 h-5" />}
            </motion.button>
          </motion.form>
        )}

        {mode === 'voice' && (
          <motion.div
            key="voice"
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
            className="flex flex-col items-center gap-4 py-4"
          >
            <motion.button
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
              onMouseDown={handleVoiceStart}
              onMouseUp={handleVoiceStop}
              onMouseLeave={() => isRecording && handleVoiceStop()}
              disabled={loading}
              className={`w-20 h-20 rounded-full flex items-center justify-center transition-all ${
                isRecording
                  ? 'bg-red-500 animate-pulse shadow-[0_0_40px_rgba(239,68,68,0.5)]'
                  : 'btn-glow'
              }`}
            >
              {loading ? (
                <Loader2 className="w-8 h-8 text-white animate-spin" />
              ) : (
                <Mic className="w-8 h-8 text-white" />
              )}
            </motion.button>
            <p className="text-dark-400 text-sm">
              {isRecording ? 'Recording... Release to send' : 'Hold to record'}
            </p>
          </motion.div>
        )}

        {mode === 'image' && (
          <motion.div
            key="image"
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
            className="flex flex-col items-center gap-4 py-4"
          >
            <input
              ref={fileInputRef}
              type="file"
              accept="image/*"
              onChange={handleImageUpload}
              className="hidden"
            />
            <motion.button
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
              onClick={() => fileInputRef.current?.click()}
              disabled={loading}
              className="btn-accent px-6 py-3 rounded-xl flex items-center gap-2 text-white"
            >
              {loading ? (
                <Loader2 className="w-5 h-5 animate-spin" />
              ) : (
                <>
                  <Camera className="w-5 h-5" />
                  Upload Todo List Image
                </>
              )}
            </motion.button>
            <p className="text-dark-400 text-sm">
              Upload a photo of your handwritten todo list
            </p>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Message Toast */}
      <AnimatePresence>
        {message && (
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
            className="mt-4 p-3 rounded-xl bg-white/5 border border-white/10 text-sm text-center"
          >
            {message}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
