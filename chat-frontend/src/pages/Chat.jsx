// import ChatBox from "../components/ChatBox";

// export default function Chat({ setUser, theme, setTheme }) {
//   const handleLogout = () => {
//     localStorage.removeItem("token");
//     setUser(false);
//   };

//   const toggleTheme = () => {
//     setTheme(theme === "dark" ? "light" : "dark");
//   };

//   return (
//     <div className="chat-page">
//       <div className="chat-header">
//         <h2>💬</h2>
//         <div className="chat-actions">
//           <button onClick={toggleTheme}>
//             {theme === "dark" ? "🌞 Light" : "🌙 Dark"}
//           </button>
//           <button onClick={handleLogout}>Logout</button>
//         </div>
//       </div>
//       <ChatBox />
//     </div>
//   );
// }

import ChatBox from "../components/ChatBox";
import DocumentSidebar from "../components/DocumentSidebar";

export default function Chat({ setUser, theme, setTheme }) {
  const username = localStorage.getItem("username");
  const tenantId = localStorage.getItem("tenantId");

  const handleLogout = () => {
    localStorage.removeItem("token");
    localStorage.removeItem("username");
    localStorage.removeItem("tenantId");
    setUser(false);
  };

  const toggleTheme = () => {
    setTheme(theme === "dark" ? "light" : "dark");
  };

  return (
    <div className="chat-page">
      <div className="chat-header">
        <h2>
          💬 Chat Panel  
          <span style={{ fontSize: "14px", marginLeft: "10px", opacity: 0.8 }}>
            ({username} | {tenantId})
          </span>
        </h2>

        <div className="chat-actions">
          <button onClick={toggleTheme}>
            {theme === "dark" ? "🌞 Light" : "🌙 Dark"}
          </button>
          <button onClick={handleLogout}>Logout</button>
        </div>
      </div>

      <div className="chat-content">
        <DocumentSidebar />
        <ChatBox />
      </div>
    </div>
  );
}
