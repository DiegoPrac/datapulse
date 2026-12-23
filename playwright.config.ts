import {defineConfig} from '@playwright/test'
export default defineConfig({testDir:'tests',testMatch:'**/*.spec.ts',workers:1,use:{baseURL:'http://localhost:8000'},webServer:[{command:'python -m uvicorn server.main:app --host 127.0.0.1 --port 8000',url:'http://127.0.0.1:8000',timeout:60000}]})
