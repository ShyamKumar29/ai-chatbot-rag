import { useState, useEffect } from "react";
import Login from "./Login";
import Chat from "./Chat";

export default function App() {
  const [user, setUser] = useState(localStorage.getItem("token"));
  const [theme, setTheme] = useState(localStorage.getItem("theme") || "dark");

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem("theme", theme);
  }, [theme]);

  return (
    <div className="app-container">
      {user ? (
        <Chat setUser={setUser} theme={theme} setTheme={setTheme} />
      ) : (
        <Login setUser={setUser} />
      )}
    </div>
  );
}
