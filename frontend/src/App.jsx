import { lazy, Suspense } from "react";
import ChatPage from "./features/chat/ChatPage.jsx";

// Admin is its own chunk so shoppers never download the portal.
const AdminPage = lazy(() => import("./features/admin/AdminPage.jsx"));

// Two routes, so plain pathname beats pulling in a router.
export default function App() {
  return window.location.pathname.startsWith("/admin")
    ? <Suspense fallback={null}><AdminPage /></Suspense>
    : <ChatPage />;
}
