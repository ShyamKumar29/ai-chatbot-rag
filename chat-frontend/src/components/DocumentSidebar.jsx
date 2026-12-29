import React, { useState, useEffect } from "react";
import axios from "axios";

export default function DocumentSidebar() {
  const [documents, setDocuments] = useState([]);
  const [uploading, setUploading] = useState(false);
  const token = localStorage.getItem("token");

  const fetchDocuments = async () => {
    try {
      const res = await axios.get("http://127.0.0.1:8000/documents/", {
        headers: { Authorization: `Bearer ${token}` }
      });
      setDocuments(res.data.documents || []);
    } catch (err) {
      console.error("Failed to fetch documents", err);
    }
  };

  useEffect(() => {
    fetchDocuments();
  }, [token]);

  const handleFileUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;

    if (file.type !== "application/pdf") {
      alert("Please upload a valid PDF document.");
      return;
    }

    setUploading(true);
    const formData = new FormData();
    formData.append("file", file);

    try {
      await axios.post("http://127.0.0.1:8000/upload_document/", formData, {
        headers: {
          Authorization: `Bearer ${token}`,
          // "Content-Type": "multipart/form-data", // axios sets this via Form(...)
        },
      });
      await fetchDocuments();
      e.target.value = null; // reset
    } catch (err) {
      console.error("Upload failed", err);
      alert("Failed to upload document.");
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="doc-sidebar">
      <div className="doc-sidebar-header">
        <h3>📄 Documents</h3>
      </div>
      
      <div className="doc-list">
        {documents.length === 0 ? (
          <p className="no-docs">No documents yet.</p>
        ) : (
          documents.map((doc, idx) => (
            <div key={idx} className="doc-item" title={doc.filename}>
              <span className="doc-name">{doc.filename}</span>
              <span className="doc-meta">{doc.chunks_count} chunks</span>
            </div>
          ))
        )}
      </div>

      <div className="doc-upload-box">
        <label className={`upload-btn ${uploading ? "disabled" : ""}`}>
          {uploading ? "Uploading..." : "Upload PDF"}
          <input 
            type="file" 
            accept=".pdf" 
            onChange={handleFileUpload} 
            disabled={uploading}
            style={{ display: "none" }}
          />
        </label>
      </div>
    </div>
  );
}
