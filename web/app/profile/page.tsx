'use client';

import { useEffect, useState } from 'react';

import { Metrics } from '../../components/metrics';
import { Shell } from '../../components/shell';
import { ErrorState, LoadingSkeleton } from '../../components/ui_states';
import { useAuth } from '../../lib/auth';
import { api } from '../../lib/api';
import type { StudentBootstrap, StudentProfile } from '../../lib/types';

export default function ProfilePage() {
  const { accessToken, user } = useAuth();
  const [profile, setProfile] = useState<StudentProfile | null>(null);
  const [bootstrap, setBootstrap] = useState<StudentBootstrap | null>(null);
  const [linkCode, setLinkCode] = useState<string | null>(null);
  const [linkExpiry, setLinkExpiry] = useState<number | null>(null);
  const [assistantCode, setAssistantCode] = useState('');
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [linkError, setLinkError] = useState<string | null>(null);
  const [linking, setLinking] = useState(false);
  const [assistantMessage, setAssistantMessage] = useState<string | null>(null);

  useEffect(() => {
    if (!accessToken || user?.role !== 'student') {
      setLoading(false);
      return;
    }

    let cancelled = false;

    const load = async (refresh = false, initial = false) => {
      if (initial) {
        setLoading(true);
      }
      setError(null);

      try {
        const nextBootstrap = await api.getStudentBootstrap(accessToken, refresh);
        if (cancelled) {
          return;
        }
        setBootstrap(nextBootstrap);
        setProfile(nextBootstrap.profile);
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Не удалось загрузить профиль');
        }
      } finally {
        if (!cancelled && initial) {
          setLoading(false);
        }
      }
    };

    void load(false, true);
    const intervalId = window.setInterval(() => {
      void load(true, false);
    }, 30000);

    return () => {
      cancelled = true;
      window.clearInterval(intervalId);
    };
  }, [accessToken, user]);

  async function refreshProfile() {
    if (!accessToken || user?.role !== 'student') {
      return;
    }

    setRefreshing(true);
    setError(null);
    try {
      const nextBootstrap = await api.getStudentBootstrap(accessToken, true);
      setBootstrap(nextBootstrap);
      setProfile(nextBootstrap.profile);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Не удалось обновить профиль');
    } finally {
      setRefreshing(false);
    }
  }

  async function generateLinkCode() {
    if (!accessToken) {
      return;
    }
    setLinking(true);
    setLinkError(null);
    try {
      const result = await api.createTelegramLinkCode(accessToken);
      setLinkCode(result.code);
      setLinkExpiry(result.expires_in_seconds);
    } catch (err) {
      setLinkError(err instanceof Error ? err.message : 'Не удалось сгенерировать код привязки');
    } finally {
      setLinking(false);
    }
  }

  async function submitAssistantCode() {
    if (!accessToken || !assistantCode.trim()) {
      return;
    }
    setAssistantMessage(null);
    setLinkError(null);
    try {
      await api.linkAssistantCode(accessToken, assistantCode.trim().toUpperCase());
      const refreshed = await api.getStudentBootstrap(accessToken, true);
      setBootstrap(refreshed);
      setProfile(refreshed.profile);
      setAssistantCode('');
      setAssistantMessage('Вы успешно стали ассистентом выбранного курса.');
    } catch (err) {
      setLinkError(err instanceof Error ? err.message : 'Не удалось привязать код ассистента');
    }
  }

  const pendingHomeworkCount = bootstrap ? bootstrap.homework.filter((item) => !item.submission_id).length : 0;

  return (
    <Shell
      title="Профиль"
      description="Ваш студенческий аккаунт, группа, Telegram-привязка и учебный snapshot данных."
      action={
        user?.role === 'student' ? (
          <button
            type="button"
            onClick={() => void refreshProfile()}
            disabled={refreshing}
            className="rounded-2xl border border-cyan-300/35 bg-cyan-300/10 px-4 py-3 text-sm text-cyan-50 transition hover:bg-cyan-300/20 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {refreshing ? 'Обновляем...' : 'Обновить сейчас'}
          </button>
        ) : null
      }
    >
      {user?.role !== 'student' ? (
        <ErrorState title="Раздел только для студентов" subtitle="Эта страница профиля доступна только для студенческих аккаунтов." />
      ) : null}
      {user?.role === 'student' && loading ? <LoadingSkeleton lines={8} /> : null}
      {user?.role === 'student' && error ? <ErrorState title="Не удалось загрузить профиль" subtitle={error} /> : null}
      {user?.role === 'student' && !loading && !error && profile ? (
        <div className="space-y-4">
          <Metrics
            items={[
              { label: 'Курсы', value: String(profile.courses_count), hint: 'Привязаны к вашей группе или snapshot Moodle' },
              { label: 'Задания', value: String(profile.homework_count), hint: 'Доступные публикации' },
              { label: 'Посещаемость', value: `${profile.attendance_percent}%`, hint: 'Общий показатель' },
              { label: 'Обновления', value: String(profile.notifications_count), hint: 'Свежие уведомления' },
              { label: 'Ассистент', value: String(profile.assistant_courses_count), hint: 'Курсы, где вы помогаете преподавателю' },
            ]}
          />
          <div className="grid gap-4 xl:grid-cols-[0.9fr_1.1fr]">
            <section className="glass soft-shadow p-5">
              <h3 className="text-lg font-semibold text-white">Аккаунт</h3>
              <div className="mt-4 space-y-3 text-sm">
                <div className="rounded-2xl border border-indigo-300/15 bg-slate-950/30 p-4">
                  <p className="text-indigo-200/60">Имя</p>
                  <p className="mt-1 text-white">{profile.name}</p>
                </div>
                <div className="rounded-2xl border border-indigo-300/15 bg-slate-950/30 p-4">
                  <p className="text-indigo-200/60">Эл. почта</p>
                  <p className="mt-1 text-white">{profile.email}</p>
                </div>
                <div className="rounded-2xl border border-indigo-300/15 bg-slate-950/30 p-4">
                  <p className="text-indigo-200/60">Группа</p>
                  <p className="mt-1 text-white">{profile.group_name ?? 'Группа пока не назначена'}</p>
                </div>
                <div className="rounded-2xl border border-indigo-300/15 bg-slate-950/30 p-4">
                  <p className="text-indigo-200/60">Telegram</p>
                  <p className="mt-1 text-white">{profile.telegram_id ?? 'Не привязан'}</p>
                  <p className="mt-4 text-indigo-200/60">Источник данных</p>
                  <p className="mt-1 text-white">
                    {profile.data_source === 'live'
                      ? 'live Moodle'
                      : profile.data_source === 'cached'
                        ? 'кэш Moodle'
                        : 'локальная база'}
                  </p>
                  <p className="mt-4 text-indigo-200/60">Последний live-снимок</p>
                  <p className="mt-1 text-white">
                    {profile.snapshot_captured_at ? new Date(profile.snapshot_captured_at).toLocaleString() : 'ещё не создан'}
                  </p>
                  <div className="mt-4 space-y-3">
                    <button
                      type="button"
                      onClick={() => void generateLinkCode()}
                      disabled={linking}
                      className="rounded-2xl border border-cyan-300/35 bg-cyan-300/10 px-4 py-3 text-sm text-cyan-50 transition hover:bg-cyan-300/20 disabled:cursor-not-allowed disabled:opacity-60"
                    >
                      {linking ? 'Генерируем...' : 'Сгенерировать код для Telegram'}
                    </button>
                    {linkCode ? (
                      <div className="rounded-2xl border border-cyan-300/20 bg-cyan-300/8 p-4">
                        <p className="text-xs uppercase tracking-[0.15em] text-cyan-100/70">Одноразовый код</p>
                        <p className="mt-2 text-3xl font-semibold tracking-[0.18em] text-cyan-300">{linkCode}</p>
                        <p className="mt-2 text-sm text-indigo-100/70">
                          Откройте Telegram-бота, отправьте `/register`, затем введите этот код. Истекает примерно через {linkExpiry ?? 0} сек.
                        </p>
                      </div>
                    ) : null}
                    {linkError ? <p className="text-sm text-rose-200">{linkError}</p> : null}
                  </div>
                </div>
                <div className="rounded-2xl border border-indigo-300/15 bg-slate-950/30 p-4">
                  <p className="text-indigo-200/60">Стать ассистентом</p>
                  <p className="mt-1 text-sm text-indigo-100/75">Введите одноразовый код от преподавателя, чтобы получить роль ассистента по курсу.</p>
                  <div className="mt-4 flex gap-2">
                    <input
                      value={assistantCode}
                      onChange={(event) => setAssistantCode(event.target.value)}
                      className="flex-1 rounded-2xl border border-indigo-300/25 bg-slate-950/40 px-4 py-3 outline-none"
                      placeholder="Код ASSIST"
                    />
                    <button
                      type="button"
                      onClick={() => void submitAssistantCode()}
                      className="rounded-2xl border border-violet-300/35 bg-violet-300/10 px-4 py-3 text-sm text-violet-100 transition hover:bg-violet-300/20"
                    >
                      Привязать
                    </button>
                  </div>
                  {assistantMessage ? <p className="mt-3 text-sm text-emerald-200">{assistantMessage}</p> : null}
                </div>
              </div>
            </section>
            <section className="glass soft-shadow p-5">
              <h3 className="text-lg font-semibold text-white">Статус студента</h3>
              <div className="mt-4 grid gap-3 md:grid-cols-2">
                <article className="rounded-2xl border border-cyan-300/20 bg-cyan-300/8 p-4">
                  <p className="text-xs uppercase tracking-[0.15em] text-cyan-100/70">Здоровье посещаемости</p>
                  <p className="mt-3 text-3xl font-semibold text-cyan-300">{profile.attendance_percent}%</p>
                  <p className="mt-2 text-sm text-indigo-100/70">Считается по последним доступным локальным или Moodle-данным.</p>
                </article>
                <article className="rounded-2xl border border-violet-300/20 bg-violet-300/8 p-4">
                  <p className="text-xs uppercase tracking-[0.15em] text-violet-100/70">Связь с ботом</p>
                  <p className="mt-3 text-xl font-semibold text-violet-200">{profile.telegram_id ? 'Подключено' : 'Ожидает привязки'}</p>
                  <p className="mt-2 text-sm text-indigo-100/70">Telegram использует ту же backend-привязку, что и ваш веб-аккаунт.</p>
                </article>
                <article className="rounded-2xl border border-emerald-300/20 bg-emerald-300/8 p-4 md:col-span-2">
                  <p className="text-xs uppercase tracking-[0.15em] text-emerald-100/70">Рабочая статистика</p>
                  <p className="mt-3 text-xl font-semibold text-emerald-100">Неотправленных заданий: {pendingHomeworkCount}</p>
                  <p className="mt-2 text-sm text-indigo-100/70">
                    Данные профиля обновляются автоматически каждые 30 секунд, а кнопка сверху запускает принудительное обновление snapshot.
                  </p>
                </article>
              </div>
            </section>
          </div>
        </div>
      ) : null}
    </Shell>
  );
}
