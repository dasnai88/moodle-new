'use client';

import { useEffect, useState } from 'react';

import { Shell } from '../../components/shell';
import { EmptyState, ErrorState, LoadingSkeleton } from '../../components/ui_states';
import { useAuth } from '../../lib/auth';
import { api } from '../../lib/api';
import type { MoodleStatus } from '../../lib/types';

const authModeLabels: Record<string, string> = {
  token: 'Токен',
  credentials: 'Логин и пароль',
  live_session: 'Живой сеанс',
  not_configured: 'Не настроено',
};

const syncStatusLabels: Record<string, string> = {
  success: 'Успешно',
  error: 'Ошибка',
  running: 'Выполняется',
};

export default function MoodlePage() {
  const { accessToken, user } = useAuth();
  const [status, setStatus] = useState<MoodleStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [testing, setTesting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  async function loadStatus(token: string) {
    const nextStatus = await api.getMoodleStatus(token);
    setStatus(nextStatus);
  }

  useEffect(() => {
    if (!accessToken || user?.role !== 'admin') {
      setLoading(false);
      return;
    }

    loadStatus(accessToken)
      .catch((err) => setError(err instanceof Error ? err.message : 'Не удалось загрузить статус Moodle'))
      .finally(() => setLoading(false));
  }, [accessToken, user]);

  async function handleSync() {
    if (!accessToken) {
      return;
    }
    setSyncing(true);
    setError(null);
    setMessage(null);
    try {
      const result = await api.syncMoodle(accessToken);
      await loadStatus(accessToken);
      setMessage(`Синхронизация Moodle завершена. Синхронизировано курсов: ${result.synced}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Не удалось синхронизировать Moodle');
    } finally {
      setSyncing(false);
    }
  }

  async function handleTestConnection() {
    if (!accessToken) {
      return;
    }
    setTesting(true);
    setError(null);
    setMessage(null);
    try {
      const result = await api.testMoodleConnection(accessToken);
      setMessage(result.message);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Не удалось проверить подключение к Moodle');
    } finally {
      setTesting(false);
    }
  }

  return (
    <Shell
      title="Moodle"
      description="Контроль интеграции Moodle, проверка подключения и ручной запуск синхронизации из админского раздела."
      action={
        user?.role === 'admin' ? (
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => void handleTestConnection()}
              disabled={testing}
              className="rounded-xl border border-indigo-300/35 bg-indigo-300/10 px-3 py-2 text-sm text-indigo-100 transition hover:bg-indigo-300/20 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {testing ? 'Проверяем...' : 'Проверить подключение'}
            </button>
            <button
              type="button"
              onClick={() => void handleSync()}
              disabled={syncing}
              className="glow rounded-xl border border-cyan-300/50 bg-cyan-300/10 px-3 py-2 text-sm text-cyan-100 transition hover:bg-cyan-300/20 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {syncing ? 'Синхронизируем...' : 'Запустить синхронизацию'}
            </button>
          </div>
        ) : null
      }
    >
      {user?.role !== 'admin' ? <ErrorState title="Раздел ограничен" subtitle="Управление интеграцией Moodle доступно только администраторам." /> : null}
      {user?.role === 'admin' && loading ? <LoadingSkeleton lines={8} /> : null}
      {user?.role === 'admin' && error ? <ErrorState title="Moodle недоступен" subtitle={error} /> : null}
      {message ? <p className="mb-4 rounded-xl border border-emerald-300/25 bg-emerald-300/10 px-4 py-3 text-sm text-emerald-100">{message}</p> : null}

      {user?.role === 'admin' && !loading && !error && status ? (
        <div className="space-y-4">
          <div className="grid gap-4 xl:grid-cols-4">
            {[
              ['Base URL', status.base_url],
              ['Режим авторизации', authModeLabels[status.auth_mode] ?? status.auth_mode],
              ['Токен', status.has_token ? 'настроен' : 'отсутствует'],
              ['Учётные данные', status.has_credentials ? 'настроены' : 'отсутствуют'],
            ].map(([label, value], index) => (
              <article key={label} className="glass soft-shadow animate-rise p-4" style={{ animationDelay: `${index * 45}ms` }}>
                <p className="text-xs uppercase tracking-[0.15em] text-indigo-200/70">{label}</p>
                <p className="mt-3 break-all text-lg font-semibold text-cyan-300">{value}</p>
              </article>
            ))}
          </div>

          <div className="grid gap-4 xl:grid-cols-[0.9fr_1.1fr]">
            <section className="glass soft-shadow p-5">
              <div className="flex items-center justify-between">
                <h3 className="text-lg font-semibold text-white">Последняя синхронизация</h3>
                <span className="rounded-full border border-cyan-300/30 bg-cyan-300/10 px-2 py-1 text-xs text-cyan-100">
                  {status.last_sync ? syncStatusLabels[status.last_sync.status] ?? status.last_sync.status : 'ещё не запускалась'}
                </span>
              </div>
              {status.last_sync ? (
                <div className="mt-4 space-y-3 text-sm">
                  <div className="rounded-2xl border border-indigo-300/15 bg-slate-950/30 p-4">
                    <p className="text-indigo-200/60">Старт</p>
                    <p className="mt-1 text-white">{new Date(status.last_sync.started_at).toLocaleString()}</p>
                  </div>
                  <div className="rounded-2xl border border-indigo-300/15 bg-slate-950/30 p-4">
                    <p className="text-indigo-200/60">Завершение</p>
                    <p className="mt-1 text-white">{status.last_sync.finished_at ? new Date(status.last_sync.finished_at).toLocaleString() : 'Ещё выполняется'}</p>
                  </div>
                  <div className="rounded-2xl border border-indigo-300/15 bg-slate-950/30 p-4">
                    <p className="text-indigo-200/60">Результат</p>
                    <p className="mt-1 text-white">{status.last_sync.message}</p>
                    <p className="mt-2 text-sm text-indigo-100/70">Синхронизировано курсов: {status.last_sync.synced}</p>
                  </div>
                </div>
              ) : (
                <EmptyState title="Истории синхронизаций пока нет" subtitle="Запустите первую синхронизацию Moodle, чтобы заполнить каталог курсов." />
              )}
            </section>

            <section className="glass soft-shadow p-5">
              <h3 className="text-lg font-semibold text-white">Журнал синхронизации</h3>
              {status.recent_logs.length ? (
                <div className="mt-4 space-y-3">
                  {status.recent_logs.map((entry, index) => (
                    <article key={`${entry.started_at}-${index}`} className="rounded-2xl border border-indigo-300/15 bg-slate-950/30 p-4">
                      <div className="flex items-start justify-between gap-4">
                        <div>
                          <p className="text-sm font-medium text-white">{entry.message}</p>
                          <p className="mt-2 text-xs text-indigo-200/60">Старт: {new Date(entry.started_at).toLocaleString()}</p>
                          <p className="text-xs text-indigo-200/60">Завершение: {entry.finished_at ? new Date(entry.finished_at).toLocaleString() : 'Ещё выполняется'}</p>
                        </div>
                        <span className={`rounded-full px-2 py-1 text-xs ${entry.status === 'success' ? 'border border-emerald-300/30 bg-emerald-300/10 text-emerald-100' : entry.status === 'error' ? 'border border-rose-300/30 bg-rose-300/10 text-rose-100' : 'border border-cyan-300/30 bg-cyan-300/10 text-cyan-100'}`}>
                          {syncStatusLabels[entry.status] ?? entry.status}
                        </span>
                      </div>
                      <p className="mt-3 text-sm text-indigo-100/75">Синхронизировано курсов: {entry.synced}</p>
                    </article>
                  ))}
                </div>
              ) : (
                <EmptyState title="Записей журнала пока нет" subtitle="Проверки подключения и синхронизации появятся здесь после первого запуска." />
              )}
            </section>
          </div>
        </div>
      ) : null}
    </Shell>
  );
}
