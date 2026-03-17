'use client';

import { FormEvent, useEffect, useState } from 'react';

import { Shell } from '../../components/shell';
import { EmptyState, ErrorState, LoadingSkeleton } from '../../components/ui_states';
import { useAuth } from '../../lib/auth';
import { api } from '../../lib/api';
import type { Group, User, UserRole } from '../../lib/types';

const initialForm = {
  name: '',
  email: '',
  password: '',
  role: 'student' as UserRole,
  group_id: '',
};

const roleLabels: Record<UserRole, string> = {
  student: 'Студент',
  teacher: 'Преподаватель',
  admin: 'Администратор',
};

export default function UsersPage() {
  const { accessToken, user } = useAuth();
  const [users, setUsers] = useState<User[]>([]);
  const [groups, setGroups] = useState<Group[]>([]);
  const [form, setForm] = useState(initialForm);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  async function loadData() {
    if (!accessToken) {
      return;
    }
    const [usersData, groupsData] = await Promise.all([api.getAdminUsers(accessToken), api.getAdminGroups(accessToken)]);
    setUsers(usersData);
    setGroups(groupsData);
  }

  useEffect(() => {
    if (!accessToken || user?.role !== 'admin') {
      setLoading(false);
      return;
    }

    loadData()
      .catch((err) => setError(err instanceof Error ? err.message : 'Не удалось загрузить пользователей'))
      .finally(() => setLoading(false));
  }, [accessToken, user]);

  function resetForm() {
    setForm(initialForm);
    setEditingId(null);
  }

  function startEdit(item: User) {
    setEditingId(item.id);
    setForm({
      name: item.name,
      email: item.email,
      password: '',
      role: item.role,
      group_id: item.group_id ? String(item.group_id) : '',
    });
    setMessage(null);
    setError(null);
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!accessToken) {
      return;
    }

    setSubmitting(true);
    setError(null);
    setMessage(null);

    try {
      const payload = {
        name: form.name,
        email: form.email,
        role: form.role,
        group_id: form.group_id ? Number(form.group_id) : null,
      };

      if (editingId) {
        const current = users.find((item) => item.id === editingId);
        await api.updateAdminUser(accessToken, editingId, {
          ...payload,
          telegram_id: current?.telegram_id ?? null,
        });
        setMessage('Пользователь обновлён.');
      } else {
        await api.createAdminUser(accessToken, {
          ...payload,
          password: form.password,
        });
        setMessage('Пользователь создан.');
      }

      await loadData();
      resetForm();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Не удалось сохранить пользователя');
    } finally {
      setSubmitting(false);
    }
  }

  async function handleDelete(userId: number) {
    if (!accessToken) {
      return;
    }
    setError(null);
    setMessage(null);
    try {
      await api.deleteAdminUser(accessToken, userId);
      await loadData();
      if (editingId === userId) {
        resetForm();
      }
      setMessage('Пользователь удалён.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Не удалось удалить пользователя');
    }
  }

  return (
    <Shell title="Пользователи" description="Контроль Moodle-пользователей, ролей, групп и Telegram-привязки со стороны администратора.">
      {user?.role !== 'admin' ? <ErrorState title="Раздел ограничен" subtitle="Справочник пользователей доступен только администраторам." /> : null}
      {user?.role === 'admin' && loading ? <LoadingSkeleton lines={8} /> : null}
      {user?.role === 'admin' && error ? <ErrorState title="Не удалось загрузить пользователей" subtitle={error} /> : null}
      {message ? <p className="mb-4 rounded-xl border border-emerald-300/25 bg-emerald-300/10 px-4 py-3 text-sm text-emerald-100">{message}</p> : null}

      {user?.role === 'admin' && !loading && !error ? (
        <div className="grid gap-4 xl:grid-cols-[0.9fr_1.1fr]">
          <form className="glass soft-shadow space-y-4 p-5" onSubmit={handleSubmit}>
            <div className="flex items-center justify-between">
              <h3 className="text-lg font-semibold text-white">{editingId ? 'Редактирование пользователя' : 'Создание пользователя'}</h3>
              {editingId ? (
                <button type="button" onClick={resetForm} className="text-sm text-indigo-200/70 transition hover:text-white">
                  Отмена
                </button>
              ) : null}
            </div>
            <p className="text-sm text-indigo-100/70">
              Основной вход выполняется через Moodle. Эта форма нужна для админской корректировки, первичной инициализации и поддержки.
            </p>
            <label className="block">
              <span className="mb-1 block text-sm text-indigo-200">Имя</span>
              <input value={form.name} onChange={(e) => setForm((c) => ({ ...c, name: e.target.value }))} className="w-full rounded-2xl border border-indigo-300/25 bg-slate-950/40 px-4 py-3 outline-none" />
            </label>
            <label className="block">
              <span className="mb-1 block text-sm text-indigo-200">Эл. почта</span>
              <input value={form.email} onChange={(e) => setForm((c) => ({ ...c, email: e.target.value }))} className="w-full rounded-2xl border border-indigo-300/25 bg-slate-950/40 px-4 py-3 outline-none" />
            </label>
            {!editingId ? (
              <label className="block">
                <span className="mb-1 block text-sm text-indigo-200">Пароль</span>
                <input type="password" value={form.password} onChange={(e) => setForm((c) => ({ ...c, password: e.target.value }))} className="w-full rounded-2xl border border-indigo-300/25 bg-slate-950/40 px-4 py-3 outline-none" />
              </label>
            ) : null}
            <label className="block">
              <span className="mb-1 block text-sm text-indigo-200">Роль</span>
              <select value={form.role} onChange={(e) => setForm((c) => ({ ...c, role: e.target.value as UserRole }))} className="w-full rounded-2xl border border-indigo-300/25 bg-slate-950/40 px-4 py-3 outline-none">
                <option value="student">Студент</option>
                <option value="teacher">Преподаватель</option>
                <option value="admin">Администратор</option>
              </select>
            </label>
            <label className="block">
              <span className="mb-1 block text-sm text-indigo-200">Группа</span>
              <select value={form.group_id} onChange={(e) => setForm((c) => ({ ...c, group_id: e.target.value }))} className="w-full rounded-2xl border border-indigo-300/25 bg-slate-950/40 px-4 py-3 outline-none">
                <option value="">Без группы</option>
                {groups.map((group) => (
                  <option key={group.id} value={group.id}>
                    {group.name}
                  </option>
                ))}
              </select>
            </label>
            <button
              type="submit"
              disabled={submitting || !form.name.trim() || !form.email.trim() || (!editingId && !form.password.trim())}
              className="glow w-full rounded-2xl border border-cyan-300/50 bg-cyan-300/10 px-4 py-3 font-medium text-cyan-50 transition hover:bg-cyan-300/20 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {submitting ? 'Сохраняем...' : editingId ? 'Обновить пользователя' : 'Создать пользователя'}
            </button>
          </form>

          {users.length ? (
            <div className="glass soft-shadow overflow-hidden">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-indigo-300/20 text-indigo-200">
                  <tr>
                    <th className="p-3">Имя</th>
                    <th className="p-3">Роль</th>
                    <th className="p-3">Группа</th>
                    <th className="p-3">Telegram</th>
                    <th className="p-3">Действия</th>
                  </tr>
                </thead>
                <tbody>
                  {users.map((item) => (
                    <tr key={item.id} className="border-b border-indigo-300/10 align-top">
                      <td className="p-3">
                        <p className="font-medium">{item.name}</p>
                        <p className="text-xs text-indigo-100/70">{item.email}</p>
                      </td>
                      <td className="p-3">{roleLabels[item.role]}</td>
                      <td className="p-3">{groups.find((group) => group.id === item.group_id)?.name ?? '-'}</td>
                      <td className="p-3">{item.telegram_id ?? 'Не привязан'}</td>
                      <td className="p-3">
                        <div className="flex gap-2">
                          <button type="button" onClick={() => startEdit(item)} className="rounded-xl border border-cyan-300/30 bg-cyan-300/10 px-3 py-2 text-xs text-cyan-100">
                            Изменить
                          </button>
                          <button type="button" onClick={() => void handleDelete(item.id)} className="rounded-xl border border-rose-300/30 bg-rose-300/10 px-3 py-2 text-xs text-rose-100">
                            Удалить
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <EmptyState title="Пользователи не найдены" subtitle="Создайте первого пользователя через форму слева." />
          )}
        </div>
      ) : null}
    </Shell>
  );
}
