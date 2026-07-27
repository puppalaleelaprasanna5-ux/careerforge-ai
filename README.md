# 🚀 CareerForge AI

### AI-Powered Resume Analysis & ATS Optimization Platform

CareerForge AI is a full-stack web application that helps job seekers evaluate and improve their resumes using Artificial Intelligence. Users can securely upload PDF resumes, receive AI-generated ATS scores, identify missing keywords, review strengths and weaknesses, and track previous analyses through a personalized dashboard.

Built with **React**, **Express.js**, **PostgreSQL**, **Prisma**, and **Groq AI**, CareerForge AI delivers an end-to-end resume analysis experience with secure authentication and real-time insights.

---

# ✨ Features

### 🔐 Authentication
- Secure user registration and login
- JWT-based authentication
- Protected routes for authorized access

### 📄 Resume Management
- Upload resumes in PDF format
- Secure file handling with Multer
- Resume storage linked to authenticated users

### 🤖 AI-Powered Resume Analysis
- ATS (Applicant Tracking System) score generation
- Skill extraction and keyword matching
- Strengths and weaknesses analysis
- Personalized improvement suggestions
- Job description matching

### 📊 Dashboard
- Personalized dashboard with analysis statistics
- Recent resume analyses
- Analysis history
- Detailed analysis reports

### 📱 User Experience
- Responsive modern UI
- Fast and intuitive navigation
- Real-time feedback with toast notifications
- Clean dashboard interface

---

# 🛠️ Tech Stack

## Frontend

| Technology | Purpose |
|------------|---------|
| React | Component-based UI development |
| Vite | Fast development and build tool |
| TypeScript | Type-safe JavaScript |
| Tailwind CSS | Utility-first CSS framework |
| TanStack Router | Client-side routing |
| Axios | API communication |

---

## Backend

| Technology | Purpose |
|------------|---------|
| Node.js | JavaScript runtime |
| Express.js | REST API development |
| Prisma ORM | Database ORM |
| PostgreSQL (Neon) | Cloud database |
| JWT | Authentication & Authorization |
| Multer | File upload handling |
| pdf-parse | PDF text extraction |

---

## AI Integration

| Technology | Purpose |
|------------|---------|
| Groq API | AI-powered resume analysis |
| Llama Model | ATS evaluation, keyword matching, and resume feedback |

---

## Development Tools

| Tool | Purpose |
|------|---------|
| Git | Version Control |
| GitHub | Source Code Hosting |
| Postman | API Testing |
| Windsurf | AI-assisted development |

---

# 📸 Screenshots

## 🏠 Landing Page

![Landing Page](./screenshots/landing.png)

---

## 🔑 Login Page

![Login](./screenshots/login.png)

---

## 📝 Register Page

![Register](./screenshots/register.png)

---

## 📊 Dashboard

![Dashboard](./screenshots/dashboard.png)

---

## 📄 Resume Upload

![Resume Upload](./screenshots/upload.png)

---

## 🤖 AI Analysis Report

![Analysis Report](./screenshots/analysis.png)

---

## 📚 Analysis History

![History](./screenshots/history.png)

---

## 📋 Analysis Details

![Analysis Details](./screenshots/details.png)

---

# 🌐 Live Demo

> 🚧 **Coming Soon**

The application will be deployed soon.

**Frontend:** Coming Soon

**Backend API:** Coming Soon

---

# 📂 Project Structure

```text
careerforge-ai/
│
├── frontend/                 # React + Vite + TypeScript
│   ├── src/
│   ├── public/
│   └── package.json
│
├── backend/                  # Express + Prisma + PostgreSQL
│   ├── prisma/
│   ├── src/
│   │   ├── controllers/
│   │   ├── routes/
│   │   ├── middleware/
│   │   ├── services/
│   │   ├── utils/
│   │   └── server.ts
│   └── package.json
│
├── screenshots/
│
├── .gitignore
├── LICENSE
└── README.md
```

---

# ⚙️ Installation

## 1. Clone the Repository

```bash
git clone https://github.com/puppalaleelaprasanna5-ux/careerforge-ai.git
cd careerforge-ai
```

---

## 2. Backend Setup

Navigate to the backend folder:

```bash
cd backend
```

Install dependencies:

```bash
npm install
```

Create a `.env` file in the backend directory and add the required environment variables (see the Environment Variables section below).

Run Prisma migrations:

```bash
npx prisma migrate dev
```

Start the backend server:

```bash
npm run dev
```

The backend will start on:

```text
http://localhost:5000
```

---

## 3. Frontend Setup

Open a new terminal and navigate to the frontend folder:

```bash
cd frontend
```

Install dependencies:

```bash
npm install
```

Start the development server:

```bash
npm run dev
```

The frontend will be available at:

```text
http://localhost:8080
```

---

## 4. Login and Start Using CareerForge AI

- Register a new account.
- Log in securely.
- Upload your resume (PDF).
- View the AI-generated ATS analysis.
- Access previous analyses from your dashboard.

---

# 🔑 Environment Variables

Create a `.env` file inside the **backend** folder.

```env
DATABASE_URL="your_postgresql_database_url"

JWT_SECRET="your_jwt_secret"

GROQ_API_KEY="your_groq_api_key"

PORT=5000
```

> **Note:** Never commit your `.env` file or secret keys to GitHub. Ensure `.env` is included in your `.gitignore`.

---

# 📡 API Endpoints

The backend exposes RESTful APIs for authentication, resume management, and AI-powered analysis.

## Authentication

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/auth/register` | Register a new user |
| POST | `/api/auth/login` | Authenticate a user |

---

## Resume

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/resume/upload` | Upload and analyze a PDF resume |
| GET | `/api/resume/history` | Get all previous resume analyses |
| GET | `/api/resume/:id` | Get a specific analysis by ID |

---

## Response Format

Successful response:

```json
{
  "success": true,
  "message": "Operation completed successfully",
  "data": {}
}
```

Error response:

```json
{
  "success": false,
  "message": "An error occurred"
}
```

---

# 🚀 Future Improvements

CareerForge AI will continue evolving with additional features, including:

- 📄 Support for DOC and DOCX resume uploads
- 🎯 Job description-based resume matching
- 📝 AI-powered cover letter generation
- 💼 Personalized job recommendations
- 📊 Resume version comparison
- 📈 Advanced analytics dashboard
- 🌐 Multi-language resume analysis
- 📱 Progressive Web App (PWA) support
- 📥 Export analysis reports as PDF
- 🤖 AI interview preparation assistant

---

# 👨‍💻 Author

**Puppala Leela Prasanna**

- 🎓 B.Tech – Artificial Intelligence & Machine Learning
- 💻 Full-Stack & AI Developer

### Connect with me

- GitHub: https://github.com/puppalaleelaprasanna5-ux

---

# 📄 License

This project is licensed under the **MIT License**.

Feel free to use, modify, and distribute this project in accordance with the license terms.

---

# ⭐ Show Your Support

If you found this project helpful or interesting:

- ⭐ Star this repository
- 🍴 Fork it to build upon it
- 💡 Share your feedback or suggestions

Your support is greatly appreciated!