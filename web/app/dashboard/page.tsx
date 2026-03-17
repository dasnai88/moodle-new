'use client';

import React, { useEffect, useState } from 'react';

import { AttendanceChart } from '../../components/attendance_chart';
import { AttendanceHeatmap } from '../../components/heatmap';
import { Metrics } from '../../components/metrics';
import { Shell } from '../../components/shell';
import { EmptyState, ErrorState, LoadingSkeleton } from '../../components/ui_states';
import { useAuth } from '../../lib/auth';
import { api } from '../../lib/api';
import type { CourseAttendanceStat, DashboardSummary, Notification, StudentBootstrap, StudentProfile, TeacherCourse } from '../../lib/types';

export default function DashboardPage() {
  const { accessToken, user } = useAuth();
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [stats, setStats] = useState<CourseAttendanceStat[]>([]);
  const [courses, setCourses] = useState<TeacherCourse[]>([]);
  const [notifications, setNotifications] = useState<Notification[]>([]);
  const [studentProfile, setStudentProfile] = useState<StudentProfile | null>(null);
  const [studentBootstrap, setStudentBootstrap] = useState<StudentBootstrap | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!accessToken || !user) {
      return;
    }

    let cancelled = false;

    const applyStudentBootstrap = (bootstrap: StudentBootstrap) => {
      if (cancelled) {
        return;
      }

      const profile = bootstrap.profile;
      setStudentProfile(profile);
      setStudentBootstrap(bootstrap);
      setNotifications(bootstrap.notifications);
      setSummary({
        courses_count: profile.courses_count,
        students_count: profile.notifications_count,
        homework_count: profile.homework_count,
        attendance_rate_today: profile.attendance_percent,
      });
      setStats([]);
      setCourses([]);
    };

    const load = async (refresh = false, initial = false) => {
      if (initial) {
        setLoading(true);
      }
      setError(null);

      try {
        if (user.role === 'student') {
          const bootstrap = await api.getStudentBootstrap(accessToken, refresh);
          applyStudentBootstrap(bootstrap);
          return;
        }

        const [teacherSummary, teacherStats, teacherCourses] = await Promise.all([
          api.getTeacherDashboard(accessToken),
          api.getTeacherStatistics(accessToken),
          api.getTeacherCourses(accessToken),
        ]);

        if (cancelled) {
          return;
        }

        setSummary(teacherSummary);
        setStats(teacherStats);
        setCourses(teacherCourses);
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Не удалось загрузить дашборд');
        }
      } finally {
        if (!cancelled && initial) {
          setLoading(false);
        }
      }
    };

    void load(false, true);

    if (user.role !== 'student') {
      return () => {
        cancelled = true;
      };
    }

    const intervalId = window.setInterval(() => {
      void load(true, false);
    }, 30000);

    return () => {
      cancelled = true;
      window.clearInterval(intervalId);
    };
  }, [accessToken, user]);

  async function handleStudentRefresh() {
    if (!accessToken || user?.role !== 'student') {
      return;
    }

    setRefreshing(true);
    setError(null);
    try {
      const bootstrap = await api.getStudentBootstrap(accessToken, true);
      const profile = bootstrap.profile;
      setStudentProfile(profile);
      setStudentBootstrap(bootstrap);
      setNotifications(bootstrap.notifications);
      setSummary({
        courses_count: profile.courses_count,
        students_count: profile.notifications_count,
        homework_count: profile.homework_count,
        attendance_rate_today: profile.attendance_percent,
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Не удалось обновить дашборд');
    } finally {
      setRefreshing(false);
    }
  }

  const pendingHomeworkCount = studentBootstrap ? studentBootstrap.homework.filter((item) => !item.submission_id).length : 0;

  const metricItems =
    user?.role === 'student' && studentProfile
      ? [
          { label: 'Мои курсы', value: String(studentProfile.courses_count), hint: 'Подтянуты из Moodle или локальной базы' },
          { label: 'Обновления', value: String(studentProfile.notifications_count), hint: 'Свежие уведомления по курсам' },
          { label: 'Нужно сдать', value: String(pendingHomeworkCount), hint: 'Незакрытые домашние задания' },
          { label: 'Посещаемость', value: `${studentProfile.attendance_percent}%`, hint: 'Текущий показатель по доступным данным' },
        ]
      : summary
        ? [
            { label: 'Курсы', value: String(summary.courses_count), hint: 'Связаны с вашим рабочим пространством' },
            { label: 'Студенты', value: String(summary.students_count), hint: 'Активные записи' },
            { label: 'Домашние задания', value: String(summary.homework_count), hint: 'Опубликованные задания' },
            { label: 'Посещаемость', value: `${summary.attendance_rate_today}%`, hint: 'Текущий показатель' },
          ]
        : [];

  const chartData = stats.map((item) => ({
    name: item.course_name,
    rate: item.present_percent,
  }));

  const heatmapCells = Array.from({ length: 84 }, (_, index) => ({
    id: `cell-${index}`,
    level: stats.length ? Number(stats[index % stats.length]?.present_percent ?? 0) : (index * 17) % 100,
  }));

  const canRender = !loading && !error && (user?.role === 'student' ? Boolean(studentProfile) : Boolean(summary));

  return (
    <Shell
      title="Дашборд"
      description={
        user?.role === 'student'
          ? 'Ваши курсы, задания, уведомления и посещаемость обновляются автоматически каждые 30 секунд.'
          : 'Оперативный обзор посещаемости, заданий и академической активности.'
      }
      action={
        user?.role === 'student' ? (
          <button
            type="button"
            onClick={() => void handleStudentRefresh()}
            disabled={refreshing}
            className="rounded-2xl border border-cyan-300/35 bg-cyan-300/10 px-4 py-3 text-sm text-cyan-50 transition hover:bg-cyan-300/20 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {refreshing ? 'Обновляем...' : 'Обновить сейчас'}
          </button>
        ) : null
      }
    >
      {loading ? <LoadingSkeleton lines={10} /> : null}
      {error ? <ErrorState title="Ошибка загрузки" subtitle={error} /> : null}

      {canRender ? (
        <div className="space-y-6">
          <Metrics items={metricItems} />

          <div className="grid gap-6 xl:grid-cols-2">
            {user?.role === 'student' ? (
              <div className="glass p-6 animate-rise">
                <div className="flex items-center justify-between gap-4">
                  <h3 className="text-sm font-bold uppercase tracking-[0.15em] text-white">Статус snapshot</h3>
                  <span className="rounded-full border border-cyan-300/20 bg-cyan-300/10 px-3 py-1 text-xs text-cyan-100/80">
                    {studentProfile?.data_source === 'live'
                      ? 'live Moodle'
                      : studentProfile?.data_source === 'cached'
                        ? 'кэш Moodle'
                        : 'локальная база'}
                  </span>
                </div>

                {studentProfile ? (
                  <div className="mt-6 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-4">
                    <p className="text-xs text-[var(--text-muted)]">Группа</p>
                    <p className="mt-1 text-lg font-semibold text-white">{studentProfile.group_name ?? 'Не назначена'}</p>
                    <p className="mt-4 text-xs text-[var(--text-muted)]">Telegram</p>
                    <p className="mt-1 text-sm text-white">{studentProfile.telegram_id ?? 'Не привязан'}</p>
                    <p className="mt-4 text-xs text-[var(--text-muted)]">Последнее обновление</p>
                    <p className="mt-1 text-sm text-white">
                      {studentProfile.snapshot_captured_at
                        ? new Date(studentProfile.snapshot_captured_at).toLocaleString()
                        : 'live-снимок ещё не создан'}
                    </p>
                  </div>
                ) : null}

                {notifications.length ? (
                  <div className="mt-6 space-y-3">
                    {notifications.slice(0, 6).map((item) => (
                      <article key={item.id} className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-4">
                        <p className="text-sm text-white">{item.message}</p>
                        <p className="mt-2 text-xs text-[var(--text-muted)]">{new Date(item.created_at).toLocaleString()}</p>
                      </article>
                    ))}
                  </div>
                ) : (
                  <EmptyState title="Уведомлений пока нет" subtitle="Новые объявления преподавателей появятся здесь." />
                )}

                <div className="mt-6 grid gap-4 md:grid-cols-2">
                  <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-4">
                    <p className="text-xs text-[var(--text-muted)]">Незакрытые задания</p>
                    <p className="mt-2 text-2xl font-semibold text-white">{pendingHomeworkCount}</p>
                  </div>
                  <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-4">
                    <p className="text-xs text-[var(--text-muted)]">Ассистентские курсы</p>
                    <p className="mt-2 text-2xl font-semibold text-white">{studentProfile?.assistant_courses_count ?? 0}</p>
                  </div>
                </div>
              </div>
            ) : (
              <>
                <AttendanceChart data={chartData} />
                <AttendanceHeatmap cells={heatmapCells} />
              </>
            )}
          </div>

          {!user || user.role === 'student' ? null : (
            <div className="glass p-6 animate-rise" style={{ animationDelay: '120ms' }}>
              <div className="mb-6 flex items-center justify-between">
                <h3 className="text-sm font-bold uppercase tracking-[0.15em] text-white">Курсы</h3>
                <span className="text-xs text-[var(--text-muted)]">{courses.length} активных</span>
              </div>
              {courses.length ? (
                <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
                  {courses.map((course) => (
                    <article key={course.id} className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-4 transition hover:border-[var(--accent-primary)]">
                      <p className="text-lg font-semibold text-white">{course.name}</p>
                      <p className="mt-2 text-sm text-[var(--text-muted)]">Преподаватель: {course.teacher_name}</p>
                      <p className="mt-4 text-sm text-[var(--text-muted)]">Студентов: {course.student_count}</p>
                      <p className="text-sm text-[var(--text-muted)]">
                        Посещаемость: <span className="font-bold text-[var(--accent-primary)]">{course.attendance_rate}%</span>
                      </p>
                    </article>
                  ))}
                </div>
              ) : (
                <EmptyState title="Курсы не найдены" subtitle="Создайте курс или выполните синхронизацию." />
              )}
            </div>
          )}
        </div>
      ) : null}
    </Shell>
  );
}
