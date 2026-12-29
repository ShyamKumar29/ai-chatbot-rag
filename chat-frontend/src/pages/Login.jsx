import { useState } from "react";
import axios from "axios";

export default function Login({ setUser }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  const handleLogin = async (e) => {
    e.preventDefault();
    try {
      const formData = new FormData();
      formData.append("email", email);
      formData.append("password", password);

      const res = await axios.post("http://127.0.0.1:8000/login/", formData);
      localStorage.setItem("token", res.data.access_token);
      localStorage.setItem("tenantId", res.data.tenant_id);
      localStorage.setItem("username", res.data.user_name);
      // // Use email as username (backend doesn’t return name)
      // localStorage.setItem("username", email);

      setUser(true);
    } catch (err) {
      alert("Invalid credentials");
    }
  };

  // const handleLogin = async (e) => {
  //   e.preventDefault();
  //   try {
  //     const formData = new FormData();
  //     formData.append("email", email);
  //     formData.append("password", password);

  //     const res = await axios.post("http://localhost/php-login.php", formData);

  //     if (res.data.status !== "success") {
  //       alert("Invalid credentials");
  //       return;
  //     }

  //     localStorage.setItem("token", res.data.token);
  //     localStorage.setItem("tenantId", res.data.tenant_id);
  //     localStorage.setItem("username", res.data.user_name);

  //     setUser(true);

  //   } catch (err) {
  //     alert("Login failed");
  //   }
  // };



  return (
    <div className="login-container">
      <div className="login-box">
        <h1>Login</h1>
        <form onSubmit={handleLogin}>
          <input
            type="email"
            placeholder="Email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
          />
          <input
            type="password"
            placeholder="Password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
          <button type="submit">Login</button>
        </form>
      </div>
    </div>
  );
}
