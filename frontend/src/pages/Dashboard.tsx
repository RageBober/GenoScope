import React, { useState, useEffect, useContext } from 'react';
import {
  Grid,
  Card,
  CardContent,
  Typography,
  Box,
  Button,
  LinearProgress,
  Chip,
  Avatar,
  IconButton,
  Menu,
  MenuItem,
  Paper,
  List,
  ListItem,
  ListItemAvatar,
  ListItemText,
  ListItemSecondaryAction,
} from '@mui/material';
import { useNavigate } from 'react-router-dom';
import {
  Activity,
  FileText,
  Database,
  TrendingUp,
  MoreVertical,
  PlayCircle,
  Clock,
  CheckCircle,
  AlertCircle,
  ArrowUpRight,
  ArrowDownRight,
  Folder,
  TestTube2,
  Dna,
} from 'lucide-react';
import { UserContext } from '../App';
import { jobsAPI, projectsAPI, samplesAPI } from '../services/api';

const Dashboard: React.FC = () => {
  const navigate = useNavigate();
  const { user } = useContext(UserContext);
  const [loading, setLoading] = useState(true);
  const [stats, setStats] = useState({
    totalAnalyses: 0,
    activeJobs: 0,
    completedToday: 0,
    storageUsed: 0,
  });

  const [recentAnalyses, setRecentAnalyses] = useState<Array<{
    id: number;
    name: string;
    status: string;
    progress: number;
    time: string;
    type: string;
  }>>([]);

  const [recentProjects, setRecentProjects] = useState<Array<{
    id: number;
    name: string;
    samples: number;
    lastModified: string;
    status: string;
  }>>([]);

  // Helper function to format relative time
  const formatRelativeTime = (dateStr: string) => {
    if (!dateStr) return 'Unknown';
    const date = new Date(dateStr);
    const now = new Date();
    const diffMs = now.getTime() - date.getTime();
    const diffMins = Math.floor(diffMs / 60000);
    const diffHours = Math.floor(diffMins / 60);
    const diffDays = Math.floor(diffHours / 24);

    if (diffMins < 1) return 'Just now';
    if (diffMins < 60) return `${diffMins} min ago`;
    if (diffHours < 24) return `${diffHours} hours ago`;
    if (diffDays === 1) return '1 day ago';
    return `${diffDays} days ago`;
  };

  useEffect(() => {
    // Fetch dashboard data
    fetchDashboardData();
  }, []);

  const fetchDashboardData = async () => {
    setLoading(true);
    try {
      // Fetch real data from API
      const [jobs, projects] = await Promise.all([
        jobsAPI.getJobs().catch(() => []),
        projectsAPI.getProjects().catch(() => []),
      ]);

      const allJobs = jobs || [];
      const today = new Date().toDateString();

      // Calculate stats from real data
      setStats({
        totalAnalyses: allJobs.length,
        activeJobs: allJobs.filter((j: any) =>
          j.status === 'running' || j.status === 'queued'
        ).length,
        completedToday: allJobs.filter((j: any) =>
          j.status === 'completed' &&
          j.completed_at &&
          new Date(j.completed_at).toDateString() === today
        ).length,
        storageUsed: 0, // TODO: get from storage API
      });

      // Map jobs to analyses format for UI
      setRecentAnalyses(allJobs.slice(0, 5).map((job: any) => ({
        id: job.id,
        name: `${job.job_type.replace('_', ' ')} - Sample ${job.sample_id}`,
        status: job.status,
        progress: job.progress || 0,
        time: job.status === 'running'
          ? `Started ${formatRelativeTime(job.started_at || job.created_at)}`
          : job.status === 'queued'
            ? 'Queued'
            : formatRelativeTime(job.completed_at || job.created_at),
        type: job.job_type,
      })));

      // Map projects
      setRecentProjects((projects || []).slice(0, 3).map((p: any) => ({
        id: p.id,
        name: p.name,
        samples: 0, // TODO: count samples per project
        lastModified: formatRelativeTime(p.updated_at || p.created_at),
        status: 'active',
      })));
    } catch (error) {
      console.error('Failed to fetch dashboard data:', error);
    } finally {
      setLoading(false);
    }
  };

  const getStatusColor = (status: string): "success" | "primary" | "warning" | "error" | "default" | "secondary" | "info" => {
    switch (status) {
      case 'completed':
        return 'success';
      case 'running':
        return 'primary';
      case 'queued':
        return 'warning';
      case 'failed':
        return 'error';
      default:
        return 'default';
    }
  };

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'completed':
        return <CheckCircle size={16} />;
      case 'running':
        return <PlayCircle size={16} />;
      case 'queued':
        return <Clock size={16} />;
      case 'failed':
        return <AlertCircle size={16} />;
      default:
        return undefined;
    }
  };

  return (
    <Box>
      {/* Welcome Section */}
      <Box sx={{ mb: 4 }}>
        <Typography variant="h4" sx={{ fontWeight: 700, mb: 1 }}>
          Welcome back, {user?.name || 'User'}!
        </Typography>
        <Typography variant="body1" color="text.secondary">
          Here's an overview of your genomic analysis platform
        </Typography>
      </Box>

      {/* Stats Cards */}
      <Grid container spacing={3} sx={{ mb: 4 }}>
        <Grid item xs={12} sm={6} md={3}>
          <Card>
            <CardContent>
              <Box sx={{ display: 'flex', alignItems: 'center', mb: 2 }}>
                <Avatar sx={{ bgcolor: 'primary.light', mr: 2 }}>
                  <Activity size={24} />
                </Avatar>
                <Box>
                  <Typography color="text.secondary" variant="body2">
                    Total Analyses
                  </Typography>
                  <Typography variant="h5" sx={{ fontWeight: 700 }}>
                    {stats.totalAnalyses}
                  </Typography>
                </Box>
              </Box>
              <Box sx={{ display: 'flex', alignItems: 'center' }}>
                <ArrowUpRight size={16} color="#10B981" />
                <Typography variant="body2" color="success.main" sx={{ ml: 0.5 }}>
                  +12% from last month
                </Typography>
              </Box>
            </CardContent>
          </Card>
        </Grid>

        <Grid item xs={12} sm={6} md={3}>
          <Card>
            <CardContent>
              <Box sx={{ display: 'flex', alignItems: 'center', mb: 2 }}>
                <Avatar sx={{ bgcolor: 'warning.light', mr: 2 }}>
                  <PlayCircle size={24} />
                </Avatar>
                <Box>
                  <Typography color="text.secondary" variant="body2">
                    Active Jobs
                  </Typography>
                  <Typography variant="h5" sx={{ fontWeight: 700 }}>
                    {stats.activeJobs}
                  </Typography>
                </Box>
              </Box>
              <Chip
                label="View all"
                size="small"
                onClick={() => navigate('/analysis')}
              />
            </CardContent>
          </Card>
        </Grid>

        <Grid item xs={12} sm={6} md={3}>
          <Card>
            <CardContent>
              <Box sx={{ display: 'flex', alignItems: 'center', mb: 2 }}>
                <Avatar sx={{ bgcolor: 'success.light', mr: 2 }}>
                  <CheckCircle size={24} />
                </Avatar>
                <Box>
                  <Typography color="text.secondary" variant="body2">
                    Completed Today
                  </Typography>
                  <Typography variant="h5" sx={{ fontWeight: 700 }}>
                    {stats.completedToday}
                  </Typography>
                </Box>
              </Box>
              <Box sx={{ display: 'flex', alignItems: 'center' }}>
                <ArrowUpRight size={16} color="#10B981" />
                <Typography variant="body2" color="success.main" sx={{ ml: 0.5 }}>
                  Above average
                </Typography>
              </Box>
            </CardContent>
          </Card>
        </Grid>

        <Grid item xs={12} sm={6} md={3}>
          <Card>
            <CardContent>
              <Box sx={{ display: 'flex', alignItems: 'center', mb: 2 }}>
                <Avatar sx={{ bgcolor: 'info.light', mr: 2 }}>
                  <Database size={24} />
                </Avatar>
                <Box>
                  <Typography color="text.secondary" variant="body2">
                    Storage Used
                  </Typography>
                  <Typography variant="h5" sx={{ fontWeight: 700 }}>
                    {stats.storageUsed}%
                  </Typography>
                </Box>
              </Box>
              <LinearProgress
                variant="determinate"
                value={stats.storageUsed}
                sx={{ height: 6, borderRadius: 3 }}
              />
            </CardContent>
          </Card>
        </Grid>
      </Grid>

      {/* Main Content Grid */}
      <Grid container spacing={3}>
        {/* Recent Analyses */}
        <Grid item xs={12} md={8}>
          <Paper sx={{ p: 3 }}>
            <Box sx={{ display: 'flex', justifyContent: 'space-between', mb: 3 }}>
              <Typography variant="h6" sx={{ fontWeight: 600 }}>
                Recent Analyses
              </Typography>
              <Button
                variant="text"
                size="small"
                onClick={() => navigate('/reports')}
              >
                View All
              </Button>
            </Box>
            <List>
              {recentAnalyses.map((analysis) => {
                const statusIcon = getStatusIcon(analysis.status);
                return (
                  <ListItem
                    key={analysis.id}
                    sx={{
                      mb: 2,
                      backgroundColor: 'grey.50',
                      borderRadius: 1,
                      '&:hover': {
                        backgroundColor: 'grey.100',
                        cursor: 'pointer',
                      },
                    }}
                    onClick={() => navigate(`/results/${analysis.id}`)}
                  >
                    <ListItemAvatar>
                      <Avatar sx={{ bgcolor: `${getStatusColor(analysis.status)}.light` }}>
                        <Dna size={24} />
                      </Avatar>
                    </ListItemAvatar>
                    <ListItemText
                      primary={
                        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                          <Typography variant="subtitle1" sx={{ fontWeight: 600 }}>
                            {analysis.name}
                          </Typography>
                          <Chip
                            label={analysis.type}
                            size="small"
                            variant="outlined"
                          />
                          {statusIcon ? (
                            <Chip
                              icon={statusIcon}
                              label={analysis.status}
                              size="small"
                              color={getStatusColor(analysis.status)}
                            />
                          ) : (
                            <Chip
                              label={analysis.status}
                              size="small"
                              color={getStatusColor(analysis.status)}
                            />
                          )}
                        </Box>
                      }
                      secondary={
                        <Box>
                          <Typography variant="body2" color="text.secondary">
                            {analysis.time}
                          </Typography>
                          {analysis.status === 'running' && (
                            <LinearProgress
                              variant="determinate"
                              value={analysis.progress}
                              sx={{ mt: 1, height: 4, borderRadius: 2 }}
                            />
                          )}
                        </Box>
                      }
                    />
                    <ListItemSecondaryAction>
                      <IconButton edge="end">
                        <MoreVertical size={20} />
                      </IconButton>
                    </ListItemSecondaryAction>
                  </ListItem>
                );
              })}
            </List>
            <Box sx={{ textAlign: 'center', mt: 2 }}>
              <Button
                variant="contained"
                startIcon={<PlayCircle />}
                onClick={() => navigate('/analysis')}
              >
                Start New Analysis
              </Button>
            </Box>
          </Paper>
        </Grid>

        {/* Recent Projects */}
        <Grid item xs={12} md={4}>
          <Paper sx={{ p: 3 }}>
            <Box sx={{ display: 'flex', justifyContent: 'space-between', mb: 3 }}>
              <Typography variant="h6" sx={{ fontWeight: 600 }}>
                Recent Projects
              </Typography>
              <Button
                variant="text"
                size="small"
                onClick={() => navigate('/projects')}
              >
                View All
              </Button>
            </Box>
            <List>
              {recentProjects.map((project) => (
                <ListItem
                  key={project.id}
                  sx={{
                    mb: 2,
                    backgroundColor: 'grey.50',
                    borderRadius: 1,
                    '&:hover': {
                      backgroundColor: 'grey.100',
                      cursor: 'pointer',
                    },
                  }}
                  onClick={() => navigate(`/projects/${project.id}`)}
                >
                  <ListItemAvatar>
                    <Avatar sx={{ bgcolor: 'primary.light' }}>
                      <Folder size={24} />
                    </Avatar>
                  </ListItemAvatar>
                  <ListItemText
                    primary={
                      <Typography variant="subtitle2" sx={{ fontWeight: 600 }}>
                        {project.name}
                      </Typography>
                    }
                    secondary={
                      <Box>
                        <Typography variant="caption" color="text.secondary">
                          {project.samples} samples • {project.lastModified}
                        </Typography>
                      </Box>
                    }
                  />
                  <Chip
                    label={project.status}
                    size="small"
                    color={project.status === 'active' ? 'success' : 'default'}
                  />
                </ListItem>
              ))}
            </List>
          </Paper>
        </Grid>
      </Grid>
    </Box>
  );
};

export default Dashboard;
