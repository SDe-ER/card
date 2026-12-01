import { createRouter, createWebHistory } from 'vue-router'
import { getSessionContext, sessionUser } from './data/session'
import { canEnter, isReviewer } from './data/management'

export const router = createRouter({
  // the same path as `frontendRoute` in vite.config.ts
  history: createWebHistory('/cdms'),
  routes: [
    { path: '/', name: 'Home', component: () => import('./pages/Home.vue') },
    { path: '/new', name: 'NewRequest', component: () => import('./pages/NewRequest.vue') },
    { path: '/requests', name: 'Requests', component: () => import('./pages/Requests.vue') },
    // FR-150: Card Daily Log. `reviewerOk`: a reviewer without an Employee record enters too (issue #359)
    {
      path: '/daily-logs',
      name: 'DailyLogs',
      meta: { reviewerOk: true },
      component: () => import('./pages/DailyLogList.vue'),
    },
    {
      path: '/daily-logs/new',
      name: 'DailyLogNew',
      meta: { reviewerOk: true },
      component: () => import('./pages/DailyLogForm.vue'),
    },
    {
      path: '/daily-logs/:name',
      name: 'DailyLogView',
      meta: { reviewerOk: true },
      component: () => import('./pages/DailyLogView.vue'),
    },
    {
      path: '/daily-logs/:name/edit',
      name: 'DailyLogEdit',
      meta: { reviewerOk: true },
      component: () => import('./pages/DailyLogForm.vue'),
    },
    // issue #359: the operator's own monthly cards, hours only (card/mobile_my_cards.py)
    { path: '/my-cards', name: 'MyCards', component: () => import('./pages/MyCards.vue') },
    {
      path: '/my-cards/:name',
      name: 'MyCardView',
      component: () => import('./pages/MyCardView.vue'),
    },
    // phase (a), DEC-20261130-002: the monthly cards of a user who reads them in Desk (list, form, actions). A wide
    // screen gets the full width; no Employee record is needed (`monthlyCards`: the server decides every call)
    {
      path: '/monthly-cards',
      name: 'MonthlyCards',
      meta: { monthlyCards: true, wide: true },
      component: () => import('./pages/MonthlyCards.vue'),
    },
    {
      path: '/monthly-cards/new',
      name: 'MonthlyCardNew',
      meta: { monthlyCards: true, wide: true },
      component: () => import('./pages/MonthlyCardForm.vue'),
    },
    {
      path: '/monthly-cards/:name',
      name: 'MonthlyCardView',
      meta: { monthlyCards: true, wide: true },
      component: () => import('./pages/MonthlyCardForm.vue'),
    },
    // phase (b): the equipment and its assignments of a user who reads them in Desk (list, form, assignments)
    {
      path: '/equipment',
      name: 'Equipment',
      meta: { equipment: true, wide: true },
      component: () => import('./pages/Equipment.vue'),
    },
    {
      path: '/equipment/new',
      name: 'EquipmentNew',
      meta: { equipment: true, wide: true, doctype: 'Card Equipment' },
      component: () => import('./pages/DocEditor.vue'),
    },
    {
      path: '/equipment/:name',
      name: 'EquipmentView',
      meta: { equipment: true, wide: true, doctype: 'Card Equipment' },
      component: () => import('./pages/DocEditor.vue'),
    },
    {
      path: '/assignments/new',
      name: 'AssignmentNew',
      meta: { equipment: true, wide: true, doctype: 'Card Equipment Assignment' },
      component: () => import('./pages/DocEditor.vue'),
    },
    {
      path: '/assignments/:name',
      name: 'AssignmentView',
      meta: { equipment: true, wide: true, doctype: 'Card Equipment Assignment' },
      component: () => import('./pages/DocEditor.vue'),
    },
    // phase (c): equipment transports of a user who reads them in Desk (list, form, transitions)
    {
      path: '/transports',
      name: 'Transports',
      meta: { transports: true, wide: true },
      component: () => import('./pages/Transports.vue'),
    },
    {
      path: '/transports/new',
      name: 'TransportNew',
      meta: { transports: true, wide: true },
      component: () => import('./pages/TransportEditor.vue'),
    },
    {
      path: '/transports/:name',
      name: 'TransportView',
      meta: { transports: true, wide: true },
      component: () => import('./pages/TransportEditor.vue'),
    },
    { path: '/catalog', name: 'Catalog', component: () => import('./pages/Catalog.vue') },
    // issue #358: management view, reviewers only (the server refuses everyone else too)
    {
      path: '/fleet',
      name: 'ManagementFleet',
      meta: { reviewer: true },
      component: () => import('./pages/ManagementFleet.vue'),
    },
    // issue #361: diesel of one machine. A reviewer sees any machine of his scope, an operator only his own
    // (`reviewerOk`: a reviewer without an Employee record enters; the server checks every call)
    {
      path: '/equipment/:name/diesel',
      name: 'EquipmentDiesel',
      meta: { reviewerOk: true },
      component: () => import('./pages/EquipmentDiesel.vue'),
    },
    {
      path: '/projects',
      name: 'ManagementProjects',
      meta: { reviewer: true },
      component: () => import('./pages/ManagementProjects.vue'),
    },
    {
      path: '/cards',
      name: 'ManagementCards',
      meta: { reviewer: true },
      component: () => import('./pages/ManagementCards.vue'),
    },
    // issue #362: maintenance reports per machine. `reviewerOk`: a reviewer without an Employee enters too
    {
      path: '/maintenance',
      name: 'MaintenanceMachines',
      meta: { reviewerOk: true },
      component: () => import('./pages/MaintenanceMachines.vue'),
    },
    {
      path: '/maintenance/machine/:equipment',
      name: 'EquipmentMaintenance',
      meta: { reviewerOk: true },
      component: () => import('./pages/EquipmentMaintenance.vue'),
    },
    {
      path: '/maintenance/machine/:equipment/new',
      name: 'MaintenanceReportNew',
      meta: { reviewerOk: true },
      component: () => import('./pages/MaintenanceReportNew.vue'),
    },
    {
      path: '/maintenance/record/:name',
      name: 'MaintenanceView',
      meta: { reviewerOk: true },
      component: () => import('./pages/MaintenanceView.vue'),
    },
    // issue #360: the in-app notifications inbox (the server lists only the user's own)
    {
      path: '/notifications',
      name: 'Notifications',
      component: () => import('./pages/Notifications.vue'),
    },
    { path: '/profile', name: 'Profile', component: () => import('./pages/Profile.vue') },
    { path: '/login', name: 'Login', component: () => import('./pages/Login.vue') },
    { path: '/no-access', name: 'NoAccess', component: () => import('./pages/NoAccess.vue') },
    { path: '/:path(.*)*', name: 'NotFound', component: () => import('./pages/NotFound.vue') },
  ],
})

// As hrms/frontend/src/main.js: guests go to the login view; a signed-in user needs a CARD role
// and an Active Employee linked to the account. A catalog viewer (Card User) opens only the
// catalog and his profile. The server checks every call regardless.
export const CATALOG_ONLY_PAGES = ['Catalog', 'Profile']

router.beforeEach(async (to) => {
  if (!sessionUser()) return to.name === 'Login' ? true : { name: 'Login' }
  if (to.name === 'NoAccess') return true
  let ctx
  try {
    ctx = await getSessionContext()
  } catch {
    // no answer from the server (offline, server error): say so and offer a retry
    return { name: 'NoAccess', query: { offline: '1' } }
  }
  // an expired session: Frappe answers as Guest and resets the user_id cookie
  if (!ctx && !sessionUser()) return { name: 'Login' }
  // whoever reads Monthly Cards in Desk opens them here, with or without an Employee or a portal role
  if (to.meta.monthlyCards && ctx?.monthly_cards) return true
  if (to.meta.equipment && ctx?.equipment) return true
  if (to.meta.transports && ctx?.transports) return true
  if (ctx?.catalog_only) return CATALOG_ONLY_PAGES.includes(String(to.name)) || { name: 'Catalog' }
  if (!ctx || !canEnter(ctx, !!to.meta.reviewer || !!to.meta.reviewerOk))
    return { name: 'NoAccess' }
  if (to.name === 'Login') return { name: 'Home' }
  // the management view is for reviewers only; the server refuses everyone else as well
  if (to.meta.reviewer && !isReviewer(ctx.roles)) return { name: 'Home' }
  return true
})
