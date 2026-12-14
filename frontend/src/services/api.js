
import axios from 'axios'

const API = axios.create({
    baseURL: 'http://127.0.0.1:8000/api',
    timeout: 30000,
})

export const getHealth = async () => {
    const response = await API.get('/health/')
    return response.data
}

export const getDashboard = async () => {
    const response = await API.get('/summary/')
    return response.data
}

export const getTraffic = async () => {
    const response = await API.get('/traffic/')
    return response.data
}

export const getIncidents = async () => {
    const response = await API.get('/incidents/')
    return response.data
}

export const getSleepingCells = async () => {
    const response = await API.get('/sleeping-cells/')
    return response.data
}

export const getCells = async () => {
    const response = await API.get('/cells/')
    return response.data
}

export default API
